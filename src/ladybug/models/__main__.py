# 文件：src/ladybug/models/__main__.py
# 作用：模型清单的命令行工具。
#
#   uv run python -m ladybug.models                    列出清单里的全部模型（含停用的）；只读 YAML，不需要 torch
#   uv run python -m ladybug.models verify [名字 …]     按清单真的造模型、喂一次假数据，核对“清单 ↔ 代码”
#                                     [--bench]      顺便测一张图在 CPU 上的推理耗时
#   uv run python -m ladybug.models scaffold           代码里登记了、清单里还没有的模型 → 打印待粘贴的 YAML 片段

import argparse
import sys
import textwrap
import time

from ladybug.common.paths import rel
from ladybug.common.text import format_table
from ladybug.common.yaml_io import dumps_yaml
from ladybug.models.catalog import ZOO_PACKAGE, default_catalog, import_all_model_files
from ladybug.models.registry import BUILDERS, declared_in


def num_classes() -> int:
    """verify 造模型时用几个类别：取 configs/datasets.yaml 里第一个数据集的类别数。

    以前这里写死 6（那是另一个项目的类别数），结果 verify 打印的参数量比训练时少了一个头的量，
    看到的人会以为"同一个模型两个参数量"。现在跟着数据集走，verify 的数字和训练日志对得上。
    datasets.yaml 读不出来时退回 10：verify 只关心"造不造得出来、前向形状对不对"。
    """
    from ladybug.common.schema import ConfigError
    from ladybug.data.config import get_dataset, load_datasets

    try:
        names = list(load_datasets())
        return len(get_dataset(names[0]).classes) if names else 10
    except (ConfigError, FileNotFoundError, OSError):
        return 10


def cmd_list(_: argparse.Namespace) -> int:
    catalog = default_catalog()
    rows = []
    for info in catalog.infos(include_disabled=True):
        status = "启用" if info.enabled else "停用"
        rows.append(
            [
                info.name,
                status,
                info.family,
                f"{info.in_channels}×{info.input_size}²",
                info.norm,
                f"{info.lr:g}",
                info.batch_size,
                info.description,
            ]
        )
    print(f"{rel(catalog.source)}：共 {len(rows)} 个模型，启用 {len(catalog.names())} 个\n")
    print(format_table(["名字", "状态", "家族", "输入", "归一化", "推荐 lr", "batch", "说明"], rows, right=[5, 6]))
    return 0


def _bench(model, x, repeat: int = 5) -> float:
    """一张图推理一次的平均秒数（先预热一次，第一次总是慢）。"""
    import torch

    with torch.no_grad():
        model(x)
        start = time.perf_counter()
        for _ in range(repeat):
            model(x)
    return (time.perf_counter() - start) / repeat


def cmd_verify(args: argparse.Namespace) -> int:
    import torch  # 只有 verify 需要 torch

    catalog = default_catalog()
    n_classes = num_classes()
    rows, failures = [], []
    for name in args.names or catalog.names():
        try:
            info = catalog.get(name)
            model = catalog.build(name, n_classes, for_inference=True).eval()
            # 按清单声明的输入造 2 张全黑的假图：(批, 通道, 高, 宽)。通道数写错，这里就会报错
            x = torch.zeros(2, info.in_channels, info.input_size, info.input_size)
            with torch.no_grad():
                out = model(x)
            if tuple(out.shape) != (2, n_classes):
                raise RuntimeError(f"输出形状应为 (2, {n_classes})，实际是 {tuple(out.shape)}")
        except Exception as e:  # 一个不通过不影响检查其余的，最后汇总
            failures.append((name, f"{type(e).__name__}: {e}"))
            continue
        n_params = sum(p.numel() for p in model.parameters())
        row = [name, f"{info.in_channels}×{info.input_size}²", f"{n_params:,}", f"{n_params * 4 / 1024**2:.1f}MB"]
        if args.bench:
            row.append(f"{_bench(model, x[:1]) * 1000:.1f}ms")
        rows.append(row)
        del model

    header = ["名字", "输入", "参数量", "大小"] + (["CPU 每张"] if args.bench else [])
    if rows:
        print(format_table(header, rows, right=[2, 3, 4]))

    # 反方向：代码里有、清单里没有的
    import_failures = import_all_model_files()
    unlisted = catalog.unlisted()
    if unlisted:
        print(
            f"\n提示：代码里登记了、清单里没有：{', '.join(unlisted)}"
            f"（uv run python -m ladybug.models scaffold 生成登记片段）"
        )
    for module, reason in import_failures.items():
        print(f"提示：{module} 导入失败（它所在的家族如果已停用，可以忽略）：{reason}")

    if failures:
        print(f"\n✗ {len(failures)} 个模型没通过：")
        for name, reason in failures:
            print(f"  {name}: {reason}")
        return 1
    print(f"\n✓ {len(rows)} 个模型全部通过")
    return 0


def _doc_line(func) -> str:
    lines = (func.__doc__ or "").strip().splitlines()
    return lines[0] if lines else ""


def cmd_scaffold(_: argparse.Namespace) -> int:
    for module, reason in import_all_model_files().items():
        print(f"# 跳过 {module}（导入失败：{reason}）", file=sys.stderr)
    catalog = default_catalog()
    unlisted = catalog.unlisted()
    if not unlisted:
        print("# 代码里登记的模型都已经在清单里了", file=sys.stderr)
        return 0

    family_of_module = {info.module: info.family for info in catalog.infos(include_disabled=True)}
    by_module: dict[str, list[str]] = {}
    for name in unlisted:
        by_module.setdefault(declared_in(name) or "?", []).append(name)

    for module, names in by_module.items():
        entries = {name: {"description": _doc_line(BUILDERS.get(name))} for name in names}
        if module in family_of_module:  # 文件已经是某个家族：只需把模型加进去
            print(f"# 加到 configs/models.yaml 的 families.{family_of_module[module]}.models 下面（已按位置缩进）：")
            print(textwrap.indent(dumps_yaml(entries), " " * 6))
        else:  # 新文件：整段新家族，defaults 按实际情况改
            short = module.removeprefix(ZOO_PACKAGE + ".")  # zoo 里的写短名，项目外的写完整路径
            family = {
                short.replace(".", "_"): {
                    "module": short,
                    "enabled": True,
                    "defaults": {"in_channels": 1, "input_size": 64, "norm": "dataset", "lr": 1e-3, "batch_size": 32},
                    "models": entries,
                }
            }
            print(
                "# 加到 configs/models.yaml 的 families: 下面（已按位置缩进；defaults 是占位值，请按模型实际情况修改）："
            )
            print(textwrap.indent(dumps_yaml(family), " " * 2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m ladybug.models", description="模型清单工具")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("list", help="列出清单里的模型（默认）")
    verify = sub.add_parser("verify", help="造模型 + 前向一次，核对清单与代码")
    verify.add_argument("names", nargs="*", help="只检查这些模型（默认：全部启用的）")
    verify.add_argument("--bench", action="store_true", help="测一张图的 CPU 推理耗时")
    sub.add_parser("scaffold", help="打印未登记模型的 YAML 片段")
    args = parser.parse_args(argv)

    commands = {None: cmd_list, "list": cmd_list, "verify": cmd_verify, "scaffold": cmd_scaffold}
    return commands[args.command](args)


if __name__ == "__main__":
    sys.exit(main())

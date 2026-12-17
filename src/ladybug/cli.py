# 文件：src/ladybug/cli.py
# 作用：全项目唯一的命令行入口。根目录不放脚本，一条命令四个动作：
#
#   uv run ladybug prepare  ladybug               扫描 → 检查 → 划分 → 统计 → 写 data/processed/ladybug/
#   uv run ladybug train    --model resnet18      训练，产物在 runs/train/<时间>-resnet18-ladybug/
#   uv run ladybug evaluate --ckpt runs/train/.../best.pt       在 test 上评估，报告写进 out 目录
#   uv run ladybug predict  --ckpt ... --source 某张图或某个文件夹
#
# 另外两个转接（不训练、不推理，只用来看清单）：
#   uv run ladybug data list|checks|inspect|prepare
#   uv run ladybug models list|verify|scaffold
#
# 这一层只做一件事：把 argv 交给对应的子模块，不解析业务参数、不 import torch。
# 真正的参数定义在各自的 cli.py 里（data/cli.py、train/cli.py、evaluate/cli.py、infer/cli.py），
# 这样每个模块都能单独 `python -m ladybug.<模块>` 运行，排查问题时不必经过这里。

import sys

__all__ = ["main", "COMMANDS"]

USAGE = """\
ladybug —— 瓢虫图像分类（10 类）

用法：uv run ladybug <命令> [参数…]

  prepare   准备数据：扫描 → 检查 → 划分 → 统计训练集均值方差
            uv run ladybug prepare ladybug
  train     训练一个模型清单里启用的模型
            uv run ladybug train --model resnet18 --epochs 20
  evaluate  用模型包在某个划分上评估（默认 val；test 要加 --final）
            uv run ladybug evaluate --split val
            uv run ladybug evaluate --split test --final
  compare   把 runs/eval/ 下的最终评估汇总成对比表
            uv run ladybug compare
  predict   单张图 / 一个文件夹推理
            uv run ladybug predict --ckpt runs/train/<运行目录>/best.pt --source 图片或文件夹

  data      数据集清单与检查：list / checks / inspect / prepare
  models    模型清单：list / verify / scaffold

公共参数（写在命令后面）：--help 看该命令的全部参数。
"""


def _prepare(argv: list[str]) -> int:
    from ladybug.data.cli import main as data_main

    return data_main(["prepare", *argv])


def _data(argv: list[str]) -> int:
    from ladybug.data.cli import main as data_main

    return data_main(argv)


def _train(argv: list[str]) -> int:
    from ladybug.train.cli import main as train_main

    return train_main(argv)


def _evaluate(argv: list[str]) -> int:
    from ladybug.evaluate.cli import main as evaluate_main

    return evaluate_main(argv)


def _predict(argv: list[str]) -> int:
    from ladybug.infer.cli import main as infer_main

    return infer_main(argv)


def _models(argv: list[str]) -> int:
    from ladybug.models.__main__ import main as models_main

    return models_main(argv)


def _compare(argv: list[str]) -> int:
    from ladybug.evaluate.compare import main as compare_main

    return compare_main(argv)


COMMANDS = {
    "prepare": _prepare,
    "train": _train,
    "evaluate": _evaluate,
    "compare": _compare,
    "predict": _predict,
    "data": _data,
    "models": _models,
}


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(USAGE)
        return 0
    if argv[0] in ("-v", "--version"):
        from ladybug import __version__

        print(f"ladybug {__version__}")
        return 0
    command, rest = argv[0], argv[1:]
    if command not in COMMANDS:
        print(f"没有这个命令：{command!r}\n\n{USAGE}", file=sys.stderr)
        return 2
    return COMMANDS[command](rest)


if __name__ == "__main__":
    sys.exit(main())

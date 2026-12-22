# 文件：src/ladybug/train/cli.py
# 作用：训练的命令行。uv run python train.py …（等价于 uv run python -m ladybug.train …）
#
#   uv run ladybug train --model smallcnn                           学习率、批大小用 models.yaml 的推荐值
#                                                                   （数据集：配置里只有一个时可以不写 --dataset）
#   uv run ladybug train --model mobilenet_v3_small --epochs 5    默认加载 ImageNet 预训练权重
#   uv run ladybug train --model vgg16 --freeze --lr 1e-3         冻结主干，只训练输出层（CPU 上推荐）
#   uv run ladybug train --model resnet18 --patience 5             验证集连续 5 轮没提升就停
#
# 产物（runs/train/<运行编号>/）：settings.yaml  metrics.csv  perf.csv  best.pt  curves.png  summary.yaml

import argparse
import sys
from dataclasses import asdict

from ladybug.common.paths import rel
from ladybug.common.perf import Timer, format_seconds
from ladybug.common.run_dir import start_run
from ladybug.common.schema import ConfigError
from ladybug.common.yaml_io import dump_yaml
from ladybug.data.config import get_dataset, load_datasets
from ladybug.data.pipeline import StaleOutputError
from ladybug.models import ModelNotAvailable, get_model_info, list_models, model_choice
from ladybug.train.dataset import load_training_data
from ladybug.train.fit import fit
from ladybug.train.session import TrainSettings, open_session

__all__ = ["main"]


def _model_arg(value: str) -> str:
    """argparse 的 type：把模型层的 ValueError 转成 argparse 认的 ArgumentTypeError。

    argparse 对 TypeError/ValueError 只会打印 "invalid _model_arg value"，只有
    ArgumentTypeError 才会把我们写的原因原样印出来。
    """
    try:
        return model_choice(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from None


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="ladybug train", description="训练一个模型清单里启用的模型")
    p.add_argument(
        "--model",
        required=True,
        type=_model_arg,
        metavar="模型名",
        help=f"configs/models.yaml 里已启用的模型：{', '.join(list_models())}",
    )
    p.add_argument("--dataset", default=None, help="数据集名（要先 prepare）；配置里只有一个数据集时可以不写")
    p.add_argument("--epochs", type=int, default=20)
    p.add_argument("--batch-size", type=int, default=None, help="不写就用 models.yaml 的推荐值")
    p.add_argument("--lr", type=float, default=None, help="不写就用 models.yaml 的推荐值")
    p.add_argument(
        "--pretrained",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="是否加载 ImageNet 预训练权重（只对 torchvision 的网络有效）",
    )
    p.add_argument("--freeze", action="store_true", help="冻结主干，只训练输出层")
    p.add_argument("--patience", type=int, default=0, help="验证准确率连续多少轮没提升就停；0 = 不提前停")
    p.add_argument("--amp", action=argparse.BooleanOptionalAction, default=None, help="混合精度；不写 = 有显卡就开")
    p.add_argument("--workers", type=int, default=0, help="DataLoader 子进程数，Windows 上先用 0")
    p.add_argument("--device", default="auto", help="auto / cpu / cuda / mps")
    p.add_argument("--seed", type=int, default=42)
    return p.parse_args(argv)


def _dataset_name(given: str | None) -> str:
    """没写 --dataset：配置里只有一个数据集就用它，否则要求写明。（代码里不写死任何数据集名）"""
    if given:
        return given
    names = list(load_datasets())
    if len(names) != 1:
        raise ConfigError(f"configs/datasets.yaml 里有 {len(names)} 个数据集（{', '.join(names)}），用 --dataset 指定")
    return names[0]


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    settings = TrainSettings(**{k: v for k, v in vars(args).items() if k not in ("model", "dataset")})
    try:
        args.dataset = _dataset_name(args.dataset)
    except ConfigError as e:
        print(f"配置错误：{e}", file=sys.stderr)
        return 2
    run, logger = start_run("train", model=args.model, dataset=args.dataset)
    try:
        info, cfg = get_model_info(args.model), get_dataset(args.dataset)
        data = load_training_data(cfg)
        session = open_session(info, data, settings)
        dump_yaml(
            run.file("settings.yaml"),
            {
                "model": info.name,
                "dataset": cfg.name,
                **asdict(settings),
                "lr_used": session.lr,
                "batch_size_used": session.batch_size,
                "amp_used": session.amp,
                "plan": session.plan,
            },
        )
        with Timer("全部训练", logger) as total:
            result = fit(session, run.dir, run.stem)
    except (ConfigError, StaleOutputError, ModelNotAvailable) as e:
        logger.error(f"{e}")  # 配置或数据需要人处理：说清楚，不打印调用栈
        return 2 if isinstance(e, ConfigError) else 1
    except Exception:
        logger.exception("训练失败")
        raise
    times = result.pop("epoch_times")
    summary = {
        "model": info.name,
        "model_options": session.options,
        "dataset": cfg.name,
        "snapshot": data.snapshot.fingerprint,
        **result,
        "total_time_s": round(total.seconds, 1),
        "mean_epoch_s": round(sum(times) / max(len(times), 1), 2),
        "checkpoint": rel(run.file("best.pt")),
    }
    dump_yaml(run.file("summary.yaml"), summary)
    logger.info(
        f"最好验证准确率 {result['best_val_acc']:.4f}（第 {result['best_epoch']} 轮），"
        f"总耗时 {format_seconds(total.seconds)}，模型包 {rel(run.file('best.pt'))}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

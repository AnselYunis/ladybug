# 文件：src/ladybug/evaluate/cli.py
# 作用：评估的命令行（uv run ladybug evaluate …，等价于 uv run python -m ladybug.evaluate …）
#
#   uv run ladybug evaluate --ckpt runs/train/<运行目录>/best.pt --split val
#   uv run ladybug evaluate --ckpt runs/train/<运行目录>/best.pt --final    在 test 上做最终评估
#
# 为什么 test 要 --final：测试集只用一次。调模型、调超参、挑早停轮次都只看 val，
# 反复在 test 上试就是在"用测试集选模型"，报出来的数字会偏乐观。加一个显式的开关，
# 让"我确认这是最后一次"变成一次有意识的操作，而不是随手敲的一条命令。
#
# 产物（runs/eval/<运行编号>/）：report.md  report.json  per_class.csv  confusion_matrix.png
#                                 predictions.csv  summary.yaml

import argparse
import sys
from pathlib import Path

from ladybug.common.paths import rel
from ladybug.common.run_dir import start_run
from ladybug.common.schema import ConfigError
from ladybug.common.yaml_io import dump_yaml
from ladybug.data.config import get_dataset
from ladybug.data.pipeline import StaleOutputError
from ladybug.evaluate.run import evaluate_checkpoint
from ladybug.model_io import DataMismatch, find_latest_checkpoint, read_checkpoint
from ladybug.train.dataset import load_training_data
from ladybug.train.env import describe_device, pick_device

__all__ = ["main"]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="ladybug evaluate", description="用模型包评估：先核对数据，再出数字")
    p.add_argument("--ckpt", default=None, help="best.pt 的路径；不写就用最近一次训练的")
    p.add_argument("--split", default="val", help="评估哪一份：val（默认）/ train / test")
    p.add_argument("--final", action="store_true", help="确认这是最终评估；split=test 时必须写")
    p.add_argument("--device", default="auto")
    p.add_argument("--batch-size", type=int, default=64)
    args = p.parse_args(argv)

    if args.split == "test" and not args.final:
        print(
            "拒绝评估：test 只在最终评估时用一次。确认这是最后一次，请加 --final。\n"
            "调模型、挑超参请看 val：uv run ladybug evaluate --split val",
            file=sys.stderr,
        )
        return 2

    ckpt_path = Path(args.ckpt) if args.ckpt else find_latest_checkpoint()
    ckpt = read_checkpoint(ckpt_path)  # 先读模型包，拿到模型名和数据集名，才能给运行起名字
    run, logger = start_run("eval", model=ckpt["model_name"], dataset=ckpt["data"]["dataset"])
    logger.info(f"模型包 {rel(ckpt_path)}（{ckpt['meta']['train_run']}，第 {ckpt['meta']['epoch']} 轮）")
    try:
        device = pick_device(args.device)
        logger.info(f"设备 {describe_device(device)}")
        data = load_training_data(get_dataset(ckpt["data"]["dataset"]))
        summary = evaluate_checkpoint(ckpt, data, args.split, run.dir, device, args.batch_size)
    except ConfigError as e:
        logger.error(f"配置错误：{e}")
        return 2
    except (StaleOutputError, DataMismatch) as e:
        logger.error(f"{e}\n评估停止：这时的结果不可信")
        return 1
    except Exception:
        logger.exception("评估失败")
        raise
    dump_yaml(run.file("summary.yaml"), {**summary, "final": bool(args.final), "checkpoint": rel(ckpt_path)})
    split = args.split
    logger.info(f"{split} 准确率 {summary[f'{split}_acc']:.4f} | macro-F1 {summary[f'{split}_macro_f1']:.4f}")
    logger.info(f"报告：{rel(run.file('report.md'))}（JSON 在同目录 report.json）")
    return 0


if __name__ == "__main__":
    sys.exit(main())

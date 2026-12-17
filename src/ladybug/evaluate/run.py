# 文件：src/ladybug/evaluate/run.py
# 作用：拿一个模型包，在某一份数据（默认 test）上评估。只认模型包：模型名、预处理方案、类别表全从里面读。
#
# 先核对数据：模型包记着训练时的快照指纹，和现在 prepare 的产物对不上就停（check_same_data）。
# 产物（out 目录里）：report.txt  per_class.csv  confusion_matrix.png  predictions.csv（summary 由调用方写）

import logging
import time
from pathlib import Path
from typing import Any

from torch.utils.data import DataLoader

from ladybug.common.perf import format_seconds
from ladybug.data.artifacts import describe
from ladybug.evaluate.metrics import prediction_table, score
from ladybug.evaluate.report import write_reports
from ladybug.model_io import check_same_data, model_from_checkpoint
from ladybug.train.dataset import SnapshotDataset, TrainingData
from ladybug.train.loops import predict_all
from ladybug.train.plots import plot_confusion
from ladybug.train.transforms import build_transforms

__all__ = ["evaluate_checkpoint"]

logger = logging.getLogger(__name__)


def evaluate_checkpoint(
    ckpt: dict, data: TrainingData, split: str, out: Path, device: str, batch_size: int = 64
) -> dict[str, Any]:
    check_same_data(ckpt, data.snapshot)
    model = model_from_checkpoint(ckpt, device)
    classes, display, plan = ckpt["data"]["classes"], ckpt["data"]["display_names"], ckpt["plan"]
    ds = SnapshotDataset(data.snapshot, split, build_transforms(plan, train=False), plan)
    loader = DataLoader(ds, batch_size=batch_size, shuffle=False)  # 评估时不打乱：顺序和 paths 对得上

    t0 = time.perf_counter()
    y_true, y_pred, probs = predict_all(model, loader, device)
    seconds = time.perf_counter() - t0
    logger.info(
        f"{split} {len(ds)} 张，推理耗时 {format_seconds(seconds)}，{len(ds) / seconds:.1f} 张/秒（含读图和预处理）"
    )

    s = score(y_true, y_pred, classes, display)
    s.per_class.to_csv(out / "per_class.csv", index=False, encoding="utf-8-sig")
    plot_confusion(s.confusion, classes, out / "confusion_matrix.png")
    table = prediction_table(ds.paths, y_true, y_pred, probs, classes)
    table.to_csv(out / "predictions.csv", index=False, encoding="utf-8-sig")
    logger.info(f"分类报告：\n{s.report}")
    logger.info(f"错了 {int((~table['correct']).sum())} 张，明细见 predictions.csv（correct=False 的行）")

    meta = ckpt["meta"]
    summary = {
        "model": ckpt["model_name"],
        "train_run": meta["train_run"],
        "dataset": data.snapshot.dataset,
        "snapshot": data.snapshot.fingerprint,
        "split": split,
        "split_fingerprint": describe(data.snapshot)["splits"][split]["fingerprint"],
        "n_params": sum(p.numel() for p in model.parameters()),
        "best_epoch": meta["epoch"],
        "val_acc": round(meta["val_acc"], 5),
        f"{split}_acc": round(s.accuracy, 5),
        f"{split}_macro_f1": round(s.macro_f1, 5),
        "images_per_s": round(len(ds) / seconds, 1),
        "device": device,
    }
    write_reports(out, summary, classes, s.per_class, s.confusion)  # report.json + report.md
    return summary

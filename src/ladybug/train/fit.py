# 文件：src/ladybug/train/fit.py
# 作用：训练循环。每轮一行指标立刻写盘；验证集更好就存模型包；可以提前停止；Ctrl+C 不丢成果。
#
# 产物（out 目录里）：metrics.csv  perf.csv  best.pt  curves.png（summary 由调用方写）

import logging
import time
from pathlib import Path
from typing import Any

import torch.nn as nn

from ladybug.common.perf import StageTimer, gpu_memory_mb
from ladybug.common.recorder import CSVRecorder
from ladybug.model_io import CKPT_NAME, data_record, save_checkpoint
from ladybug.train.loops import evaluate, train_one_epoch
from ladybug.train.plots import plot_curves
from ladybug.train.session import Session

__all__ = ["fit"]

logger = logging.getLogger(__name__)


def _save_best(s: Session, out: Path, epoch: int, val_acc: float, run_name: str) -> None:
    cfg = s.data.config
    save_checkpoint(
        out / CKPT_NAME,
        s.model,
        model_name=s.info.name,
        model_options=s.options,
        plan=s.plan,
        data=data_record(s.data.snapshot, cfg.display_names, cfg.fingerprint),
        meta={
            "epoch": epoch,
            "val_acc": val_acc,
            "train_run": run_name,
            "lr": s.lr,
            "batch_size": s.batch_size,
            "seed": s.settings.seed,
        },
    )


def fit(s: Session, out: Path, run_name: str) -> dict[str, Any]:
    """返回 {epochs_done, best_epoch, best_val_acc, stopped_early, interrupted, epoch_times}。"""
    metrics, perf_log = CSVRecorder(out / "metrics.csv"), CSVRecorder(out / "perf.csv")
    perf = StageTimer(sync=None)
    loss_fn = nn.CrossEntropyLoss()
    n_train, epochs = len(s.loaders["train"].dataset), s.settings.epochs
    best_acc, best_epoch, stale, times = -1.0, 0, 0, []
    stopped_early = interrupted = False
    try:
        for epoch in range(1, epochs + 1):
            perf.reset()
            t0, lr = time.perf_counter(), s.optimizer.param_groups[0]["lr"]
            train_loss, train_acc = train_one_epoch(
                s.model, s.loaders["train"], loss_fn, s.optimizer, s.device, perf, s.scaler, s.amp
            )
            with perf.stage("验证"):
                val_loss, val_acc = evaluate(s.model, s.loaders["val"], loss_fn, s.device)
            s.scheduler.step()
            times.append(time.perf_counter() - t0)
            metrics.append(
                {
                    "epoch": epoch,
                    "lr": round(lr, 8),
                    "train_loss": round(train_loss, 5),
                    "train_acc": round(train_acc, 5),
                    "val_loss": round(val_loss, 5),
                    "val_acc": round(val_acc, 5),
                    "epoch_s": round(times[-1], 2),
                    "samples_per_s": round(n_train / times[-1], 1),
                    "gpu_mem_mb": gpu_memory_mb(reset=True),
                }
            )
            perf_log.extend([{"epoch": epoch, **row} for row in perf.summary()])
            mark = ""
            if val_acc > best_acc:
                best_acc, best_epoch, stale = val_acc, epoch, 0
                _save_best(s, out, epoch, val_acc, run_name)
                mark = "  ★ 保存 best.pt"
            else:
                stale += 1
            logger.info(
                f"epoch {epoch:3d}/{epochs} | lr {lr:.2e} | train {train_loss:.4f} / {train_acc:.4f} | "
                f"val {val_loss:.4f} / {val_acc:.4f} | {times[-1]:.1f}s{mark}"
            )
            if epoch in (1, epochs):
                perf.log_table(logger, f"第 {epoch} 轮分段耗时")
            if s.settings.patience and stale >= s.settings.patience:
                logger.info(f"提前停止：已连续 {stale} 轮没有超过第 {best_epoch} 轮的 {best_acc:.4f}")
                stopped_early = True
                break
    except KeyboardInterrupt:
        logger.warning(f"手动中断：已完成 {len(times)} 轮，best.pt 仍可用")
        interrupted = True
    if times:
        plot_curves(out / "metrics.csv", out / "curves.png")
    return {
        "epochs_done": len(times),
        "best_epoch": best_epoch,
        "best_val_acc": round(best_acc, 5),
        "stopped_early": stopped_early,
        "interrupted": interrupted,
        "epoch_times": times,
    }

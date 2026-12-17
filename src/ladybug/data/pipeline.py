# -*- coding: utf-8 -*-
# 文件：src/ladybug/data/pipeline.py
# 作用：把各个步骤串起来。只负责“编排”，具体怎么扫、怎么查、怎么分都在别的文件里。
#
#   prepare(cfg)        扫描 → 按 exclude 剔除 → 划分前检查 → 划分 → 划分后检查 → 统计 → 写盘
#   inspect(cfg)        扫描 → 按 exclude 剔除 → 划分前检查，只看不写（审核用）
#   load_prepared(cfg)  读回产物；产物和当前配置对不上（改过配置、换过种子）就报错，不让用过期的数据

import logging
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from ladybug.common.paths import PROCESSED_DIR, rel
from ladybug.common.perf import Timer
from ladybug.data.artifacts import read_snapshot, write_outputs
from ladybug.data.checks import CheckReport, DataCheckError, run_checks
from ladybug.data.config_model import DatasetConfig
from ladybug.data.snapshot import Snapshot
from ladybug.data.stats import channel_mean_std
from ladybug.data.steps import apply_exclusions, check_before_split, log_report, scan, split, with_seed

__all__ = ["PrepareResult", "processed_dir", "prepare", "inspect", "load_prepared", "StaleOutputError"]

logger = logging.getLogger(__name__)
TRAIN = "train"           # 均值 / 标准差只用这一份算


class StaleOutputError(RuntimeError):
    """产物不是用当前配置准备的。"""


@dataclass(frozen=True)
class PrepareResult:
    snapshot: Snapshot
    reports: tuple[CheckReport, ...]
    mean: list[float]
    std: list[float]
    output_dir: Path


def processed_dir(dataset: str) -> Path:
    return PROCESSED_DIR / dataset          # 每个数据集一个目录，互不覆盖


def _counts(cfg: DatasetConfig, snap: Snapshot, frame=None) -> str:
    counts = snap.class_counts(frame)
    return f"共 {int(counts.sum())} 张 | " + "  ".join(f"{cfg.display(c)}={n}" for c, n in counts.items())


def inspect(cfg: DatasetConfig) -> tuple[Snapshot, CheckReport]:
    with Timer("扫描", logger):
        raw = scan(cfg)
    logger.info(f"原始快照 {raw.fingerprint}：{_counts(cfg, raw)}")
    clean = apply_exclusions(raw, cfg)
    return clean, check_before_split(clean, cfg, raise_on_fail=False)


def prepare(cfg: DatasetConfig, *, seed: int | None = None, output_dir: Path | None = None) -> PrepareResult:
    cfg = replace(cfg, split=with_seed(cfg.split, seed))      # 产物记下的是“实际用的”配置
    with Timer("扫描", logger):
        raw = scan(cfg)
    logger.info(f"原始快照 {raw.fingerprint}：{_counts(cfg, raw)}")
    clean = apply_exclusions(raw, cfg)
    with Timer("划分前检查", logger):
        before = check_before_split(clean, cfg)
    with Timer("划分", logger):
        parted = split(clean, cfg.split)
    for name in parted.splits:
        logger.info(f"{name:5s}：{_counts(cfg, parted, parted.part(name))}")
    after = run_checks(parted, cfg.checks_after_split, stage="after_split")
    log_report(after)
    if not after.ok:
        raise DataCheckError(after)
    reports = [before, after]

    if TRAIN not in parted.splits:
        raise ValueError(f"统计均值 / 标准差需要一份叫 {TRAIN!r} 的划分，现在只有 {list(parted.splits)}")
    with Timer("统计训练集均值和标准差", logger):
        mean, std = channel_mean_std(parted, TRAIN, cfg.channels)
    extra = {"config_fingerprint": cfg.fingerprint, "split_method": asdict(cfg.split),
             "normalize": {"from_split": TRAIN, "channels": cfg.channels, "mean": mean, "std": std}}
    out = write_outputs(output_dir or processed_dir(cfg.name), parted,
                        reports=[r.to_dict() for r in reports], extra=extra)
    logger.info(f"均值 {mean}  标准差 {std}  快照 {parted.fingerprint} → 已写入 {rel(out)}/")
    return PrepareResult(parted, tuple(reports), mean, std, out)


def load_prepared(cfg: DatasetConfig, directory: Path | None = None) -> Snapshot:
    """训练、评估都从这里拿数据：snap.part("train")。会核对指纹，也会核对产物是不是用当前配置准备的。"""
    directory = directory or processed_dir(cfg.name)
    snap, meta = read_snapshot(directory)
    if meta.get("config_fingerprint") != cfg.fingerprint:
        raise StaleOutputError(f"{rel(directory)} 是用另一份配置准备的（产物 {meta.get('config_fingerprint')}，"
                               f"当前 {cfg.fingerprint}）：改过 datasets.yaml 或用过 --seed。请重新 prepare")
    return snap

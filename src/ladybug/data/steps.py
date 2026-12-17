# -*- coding: utf-8 -*-
# 文件：src/ladybug/data/steps.py
# 作用：流水线的几个步骤。每一步只吃快照、吐快照（或报告），可以单独调用、单独测试：
#
#   scan                配置 → 原始快照 S0
#   apply_exclusions    S0 → 按配置里人写下的 exclude 清单剔除 → S1（没有清单时就是 S0）
#   check_before_split  对“真正要用的”那个快照做划分前检查 → 报告；不通过就停
#   split               S1 → 带 split 列的 S2
#
# 顺序是“先执行人的决定，再检查结果”：检查看到的就是将要拿去划分、训练的数据。
# 这里没有任何具体数据集的知识（数据集名、扩展名、尺寸都不出现），全部来自 DatasetConfig。

import inspect
import logging

from ladybug.common.paths import rel
from ladybug.common.schema import ConfigError
from ladybug.data.checks import CheckReport, DataCheckError, Status, run_checks
from ladybug.data.config_model import DatasetConfig, MethodSpec
from ladybug.data.derive import add_split, drop_rows
from ladybug.data.layouts import LAYOUTS
from ladybug.data.snapshot import Snapshot
from ladybug.data.splitters import SPLITTERS
from ladybug.data.table import standardize

__all__ = ["scan", "apply_exclusions", "check_before_split", "split", "with_seed"]

logger = logging.getLogger(__name__)


def log_report(report: CheckReport) -> None:
    clean = all(r.status in (Status.PASSED, Status.SKIPPED) for r in report.results)
    logger.log(logging.INFO if clean else logging.WARNING, report.table())


def scan(cfg: DatasetConfig) -> Snapshot:
    if not cfg.root.is_dir():
        raise FileNotFoundError(f"数据集 {cfg.name} 的 root 不存在：{cfg.root}\n"
                                f"请把数据放到这里，或修改 {rel(cfg.source)} 里的 root")
    raw = LAYOUTS.get(cfg.layout.method)(cfg.root, **cfg.layout.params)
    table = standardize(raw, cfg.classes, root=cfg.root, source=f"{cfg.name} / {cfg.layout.method}")
    return Snapshot.create(table, dataset=cfg.name, root=cfg.root, classes=cfg.classes)


def apply_exclusions(snap: Snapshot, cfg: DatasetConfig) -> Snapshot:
    """执行人的决定。清单里有快照中没有的路径，说明决定已经过期（文件删了、改名了），报错让人重新审核。"""
    if not cfg.exclude:
        return snap
    if stale := sorted(set(cfg.exclude) - set(snap.frame["path"])):
        raise ConfigError(f"{rel(cfg.source)} › datasets.{cfg.name}.exclude: {len(stale)} 个路径不在扫描结果里"
                        f"（{stale[:3]}）。文件被删了或改名了？重新审核后更新清单")
    clean = drop_rows(snap, cfg.exclude)
    logger.info(f"按 exclude 清单剔除 {len(cfg.exclude)} 行 → 快照 {clean.fingerprint}")
    return clean


def check_before_split(snap: Snapshot, cfg: DatasetConfig, *, raise_on_fail: bool = True) -> CheckReport:
    report = run_checks(snap, cfg.checks_before_split, stage="before_split")
    log_report(report)
    if raise_on_fail and not report.ok:
        raise DataCheckError(report)
    return report


def with_seed(spec: MethodSpec, seed: int | None) -> MethodSpec:
    """命令行的 --seed 覆盖配置里的种子。划分方法没有 seed 参数时报错，而不是悄悄忽略。"""
    if seed is None:
        return spec
    if "seed" not in inspect.signature(SPLITTERS.get(spec.method)).parameters:
        raise ValueError(f"划分方法 {spec.method} 没有 seed 参数，不能用 --seed 覆盖")
    return MethodSpec(spec.method, {**spec.params, "seed": seed})


def split(snap: Snapshot, spec: MethodSpec) -> Snapshot:
    assignment = SPLITTERS.get(spec.method)(snap.frame, **spec.params)
    return add_split(snap, assignment, note=f"划分：{spec.method}")

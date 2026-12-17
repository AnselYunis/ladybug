# -*- coding: utf-8 -*-
# 文件：src/ladybug/data/checks/split.py
# 作用：划分之后才能做的检查（requires_split=True，只能写在 after_split 里）。

from collections.abc import Iterator

import pandas as pd

from ladybug.data.checks.findings import Finding, error, preview
from ladybug.data.checks.registry import register_check
from ladybug.data.fingerprint import HASH_COLUMN
from ladybug.data.snapshot import Snapshot


@register_check("split_class_coverage", requires_split=True)
def split_class_coverage(snap: Snapshot, min_per_class: int = 1) -> Iterator[Finding]:
    """每一份里每个类别都至少有 min_per_class 张（否则那一份上该类的指标没有意义）"""
    frame = snap.frame
    table = pd.crosstab(frame["split"], frame["class_name"]).reindex(
        index=list(snap.splits), columns=list(snap.classes), fill_value=0)
    lacking = [f"{s}/{c}={n}" for s, row in table.iterrows() for c, n in row.items() if n < min_per_class]
    if lacking:
        yield error(f"{len(lacking)} 处类别样本不足 {min_per_class} 张：{preview(lacking, 5)}")


@register_check("split_leakage", requires_split=True)
def split_leakage(snap: Snapshot) -> Iterator[Finding]:
    """内容相同的图不能分到不同的份里（否则测试集“见过”训练数据，指标虚高）"""
    frame = snap.frame
    spread = frame.groupby(HASH_COLUMN)["split"].nunique()
    leaked = frame[frame[HASH_COLUMN].isin(spread[spread > 1].index)].sort_values("path")
    if len(leaked):
        pairs = [f"{p}（{s}）" for p, s in zip(leaked["path"], leaked["split"])]
        yield error(f"{(spread > 1).sum()} 组内容相同的图分到了不同的份里：{preview(pairs, 4)}",
                    paths=leaked["path"])

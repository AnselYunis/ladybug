# -*- coding: utf-8 -*-
# 文件：src/ladybug/data/derive.py
# 作用：从一个快照派生出新快照的两种操作。只能“删行”或“加列”，不能改已有的格子。
#
#   drop_rows(snap, {路径: 原因})          剔除若干行，原因记进 dropped（M10 写成 dropped.csv）
#   add_split(snap, 每行去哪一份, 说明)     加上 split 列
#
# 都是“旧快照 + 参数 → 新快照”，旧快照原样不动，所以随时可以回头比较。

from collections.abc import Mapping

import pandas as pd

from ladybug.data.fingerprint import HASH_COLUMN
from ladybug.data.snapshot import Snapshot

__all__ = ["drop_rows", "add_split"]


def drop_rows(snap: Snapshot, reasons: Mapping[str, str]) -> Snapshot:
    frame = snap.frame
    if unknown := set(reasons) - set(frame["path"]):
        raise ValueError(f"要剔除的 {len(unknown)} 个路径不在快照 {snap.fingerprint} 里：{sorted(unknown)[:3]}")
    gone = frame["path"].isin(reasons)
    removed = frame.loc[gone, ["path", "class_name", HASH_COLUMN]]
    removed = removed.assign(reason=removed["path"].map(reasons))
    dropped = removed if snap.dropped.empty else pd.concat([snap.dropped, removed], ignore_index=True)
    return snap.derive(frame[~gone], f"剔除 {len(removed)} 行", dropped=dropped)


def add_split(snap: Snapshot, assignment: pd.Series, note: str) -> Snapshot:
    """assignment 与 snap.frame 逐行对应；是 Categorical 时，类别顺序就是各份的顺序（train、val、test）。"""
    frame = snap.frame
    if "split" in frame.columns:
        raise ValueError(f"快照 {snap.fingerprint} 已经划分过了")
    if not assignment.index.equals(frame.index) or assignment.isna().any():
        raise ValueError("划分结果和快照的行对不上，或者有行没有分到任何一份")
    if isinstance(assignment.dtype, pd.CategoricalDtype):
        order = [str(c) for c in assignment.cat.categories]
    else:
        order = sorted(assignment.astype(str).unique())
    return snap.derive(frame.assign(split=assignment.astype(str).to_numpy()), note, splits=order)

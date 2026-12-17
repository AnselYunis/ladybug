# -*- coding: utf-8 -*-
# 文件：src/ladybug/data/table.py
# 作用：“标准表”这份契约。不管数据在磁盘上怎么放，扫描完都变成同一种表：
#
#   path          相对数据集 root 的路径，正斜杠：Cr_1.bmp、cat/001.png
#   class_name    扫描函数认出来的类别名（文件名前缀、文件夹名……）
#   label         类别在 classes 里的位置 0、1、2……；不在 classes 里的记 -1（UNKNOWN）
#   source_split  可选：数据自带划分时，原来属于哪一份
#
# 类别不认识的行不在这里删：删不删由检查项 class_known 决定（M7），删了会留下记录。
# 这里只做“每个扫描函数都需要”的收尾：查列、统一路径写法、查重复和缺失、编号、排序。

import logging
from collections.abc import Sequence
from pathlib import Path

import pandas as pd

__all__ = ["COLUMNS", "UNKNOWN", "standardize"]

logger = logging.getLogger(__name__)

COLUMNS = ("path", "class_name", "label")     # 标准表必有的三列
UNKNOWN = -1                                  # 类别不在 classes 里时的 label


def standardize(raw: pd.DataFrame, classes: Sequence[str], *, root: Path, source: str) -> pd.DataFrame:
    """扫描函数的产物 → 标准表。source：这张表从哪来，写进报错，如 "ladybug / class_folders"。"""
    missing = {"path", "class_name"} - set(raw.columns)
    if missing:
        raise ValueError(f"{source}：扫描结果缺少列 {sorted(missing)}（这是扫描函数的 bug）")
    if raw.empty:
        raise FileNotFoundError(f"{source}：在 {root} 下没有扫描到图像，检查 root 和 extensions")

    table = raw.astype({"path": str, "class_name": str})
    table["path"] = table["path"].str.replace("\\", "/", regex=False).str.removeprefix("./")

    repeated = table.loc[table["path"].duplicated(), "path"].tolist()
    if repeated:
        raise ValueError(f"{source}：同一个路径出现了多次：{repeated[:3]}")
    absent = [p for p in table["path"] if not (root / p).is_file()]
    if absent:
        raise FileNotFoundError(f"{source}：{len(absent)} 个文件不存在，例如 {absent[:3]}（路径应相对 {root}）")

    label_of = {name: i for i, name in enumerate(classes)}
    table["label"] = table["class_name"].map(label_of).fillna(UNKNOWN).astype(int)
    unknown = int((table["label"] == UNKNOWN).sum())
    if unknown:
        logger.info(f"{source}：{unknown} 个文件的类别不在 classes 里，label 记为 {UNKNOWN}，交给 class_known 检查")

    extra = ["source_split"] if "source_split" in table.columns else []
    return table[[*COLUMNS, *extra]].sort_values("path", ignore_index=True)

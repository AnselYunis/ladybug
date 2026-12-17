# -*- coding: utf-8 -*-
# 文件：src/ladybug/data/layouts/builtin.py
# 作用：四种常见的组织形式。每个函数只管“找文件 + 认类别”，都很短。

import logging
from pathlib import Path, PurePosixPath

import pandas as pd

from ladybug.data.layouts.base import DEFAULT_EXTENSIONS, list_files, register_layout

logger = logging.getLogger(__name__)


@register_layout("filename_prefix")
def filename_prefix(root: Path, separator: str = "_", extensions: tuple[str, ...] = DEFAULT_EXTENSIONS,
                    recursive: bool = True) -> pd.DataFrame:
    """类别写在文件名前缀里：Cr_12.bmp → Cr（类别写在文件名最前面的那种数据）"""
    paths = list_files(root, extensions, recursive)
    classes = [PurePosixPath(p).stem.split(separator)[0] for p in paths]
    return pd.DataFrame({"path": paths, "class_name": classes})


@register_layout("class_folders")
def class_folders(root: Path, extensions: tuple[str, ...] = DEFAULT_EXTENSIONS) -> pd.DataFrame:
    """每个类别一个文件夹：root/<类别>/xxx.png（torchvision ImageFolder 的格式）"""
    found = list_files(root, extensions)
    paths = [p for p in found if "/" in p]
    if skipped := len(found) - len(paths):
        logger.warning(f"class_folders：{skipped} 个文件直接放在 root 下，不属于任何类别文件夹，已跳过")
    return pd.DataFrame({"path": paths, "class_name": [p.split("/")[0] for p in paths]})


@register_layout("split_folders")
def split_folders(root: Path, extensions: tuple[str, ...] = DEFAULT_EXTENSIONS) -> pd.DataFrame:
    """已经划分好的：root/<划分>/<类别>/xxx.png。配合 split.method: predefined 沿用原划分"""
    rows = [p.split("/") for p in list_files(root, extensions) if p.count("/") >= 2]
    return pd.DataFrame({"path": ["/".join(r) for r in rows],
                         "class_name": [r[1] for r in rows], "source_split": [r[0] for r in rows]})


@register_layout("csv_index")
def csv_index(root: Path, file: str = "labels.csv", path_column: str = "path",
            class_column: str = "class_name", split_column: str | None = None) -> pd.DataFrame:
    """有一份清单文件：root/labels.csv，每行一张图（路径相对 root），类别列写类别名"""
    table = pd.read_csv(root / file, dtype=str, keep_default_na=False)
    wanted = {"path": path_column, "class_name": class_column, "source_split": split_column}
    missing = [c for c in wanted.values() if c and c not in table.columns]
    if missing:
        raise ValueError(f"{root / file} 里没有列 {missing}（有的列：{list(table.columns)}）")
    return pd.DataFrame({new: table[old] for new, old in wanted.items() if old})

# -*- coding: utf-8 -*-
# 文件：src/ladybug/data/layouts/base.py
# 作用：组织形式（layout）的注册表，以及所有扫描函数共用的 list_files。
#
# 扫描函数只做两件事：找到图像文件、认出每张图的类别，返回 path / class_name 两列
# （数据自带划分时再加 source_split）。其余收尾统一交给 table.standardize。
#
#   @register_layout("my_layout")
#   def my_layout(root: Path, 参数: 类型 = 默认值) -> pd.DataFrame: ...
#
# 第一个参数 root 由程序传入；其余参数写在 datasets.yaml 的 layout.params 里，按类型标注校验。

from collections.abc import Callable, Sequence
from pathlib import Path

import pandas as pd

from ladybug.common.registry import Registry

__all__ = ["LAYOUTS", "register_layout", "list_files", "DEFAULT_EXTENSIONS"]

LAYOUTS: Registry[Callable[..., pd.DataFrame]] = Registry("数据组织方式")
register_layout = LAYOUTS.register

DEFAULT_EXTENSIONS = (".bmp", ".png", ".jpg", ".jpeg", ".tif", ".tiff")


def list_files(root: Path, extensions: Sequence[str] = DEFAULT_EXTENSIONS, recursive: bool = True) -> list[str]:
    """root 下的图像文件，返回相对路径（正斜杠），按字符串排序。

    - 只认 extensions 里的扩展名，不区分大小写：Thumbs.db、说明.txt 自然被排除；
    - 跳过 . 开头的文件和文件夹（.DS_Store、.ipynb_checkpoints）；
    - 按字符串排序，不按 Path 排序：Windows 上 Path 比较不区分大小写，两个系统的顺序会不同。
    """
    wanted = {("." + e.lstrip(".")).lower() for e in extensions}
    found = []
    for p in root.rglob("*") if recursive else root.glob("*"):
        relative = p.relative_to(root)
        if any(part.startswith(".") for part in relative.parts):
            continue
        if p.suffix.lower() in wanted and p.is_file():
            found.append(relative.as_posix())
    return sorted(found)

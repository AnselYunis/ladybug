# -*- coding: utf-8 -*-
# 文件：src/ladybug/data/fingerprint.py
# 作用：两种“身份证”。
#   内容哈希：一个文件的字节 → 16 位十六进制。文件名不变、内容换了，哈希就变。
#   指纹    ：一整张表 → 12 位十六进制。任何一格、任何一张图的内容变了，指纹都变。

import hashlib
from collections.abc import Sequence
from pathlib import Path

import pandas as pd

__all__ = ["HASH_COLUMN", "hash_bytes", "hash_file", "fingerprint_of"]

HASH_COLUMN = "content_hash"

_HASH_LEN = 16          # 64 位：一百万张图撞车的概率约十亿分之三
_FINGERPRINT_LEN = 12   # 指纹给人看、写进日志，12 位够用（沿用旧版习惯）


def hash_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:_HASH_LEN]


def hash_file(path: Path) -> str:
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()[:_HASH_LEN]


def fingerprint_of(frame: pd.DataFrame, classes: Sequence[str]) -> str:
    """表 → 指纹。

    - 与行的先后、列的先后无关：先按 path 排序、按列名排序再算；
    - 类别表的顺序算在内：同一个 label 0，类别表不同，含义就不同；
    - 不含数据所在的绝对路径（path 是相对 root 的）：数据挪个位置，指纹不变。
    """
    columns = sorted(frame.columns)
    h = hashlib.sha256()
    h.update(("classes=" + "\x1f".join(classes) + "\n").encode("utf-8"))
    h.update(("columns=" + "\x1f".join(columns) + "\n").encode("utf-8"))
    for row in frame.sort_values("path")[columns].itertuples(index=False, name=None):
        h.update(("\x1f".join(map(str, row)) + "\n").encode("utf-8"))
    return h.hexdigest()[:_FINGERPRINT_LEN]

# -*- coding: utf-8 -*-
# 文件：src/ladybug/data/snapshot.py
# 作用：快照 = 冻结的标准表 + 每个文件的内容哈希 + 整体指纹。检查、划分、统计都只认快照。
#
#   Snapshot.create(table, ...)           扫描结果 → 原始快照（读一遍所有文件，算内容哈希）
#   snap.frame / part / class_counts      只读访问：给出去的都是副本
#   snap.read_bytes / open_image          读图：先核对内容哈希，对不上直接报错
#   snap.derive(新表, 说明)               派生新快照（剔除、划分见 derive.py），旧的不变
#
# 每个快照都带着来历：lineage 是从原始快照到自己的每一步，dropped 是一路上被剔除的行。

import io
from collections.abc import Callable, Sequence
from pathlib import Path

import pandas as pd
from PIL import Image

from ladybug.data.fingerprint import HASH_COLUMN, fingerprint_of, hash_bytes, hash_file

__all__ = ["Snapshot", "SnapshotIntegrityError"]

_NO_DROPS = pd.DataFrame(columns=["path", "class_name", HASH_COLUMN, "reason"])


class SnapshotIntegrityError(RuntimeError):
    """快照和实际数据对不上：文件在快照之后被改过，或者快照内部的表被改过。"""


class Snapshot:
    def __init__(self, frame: pd.DataFrame, *, dataset: str, root: Path, classes: Sequence[str], note: str,
                history: tuple = (), splits: Sequence[str] = (), dropped: pd.DataFrame | None = None):
        self._frame = frame.sort_values("path", ignore_index=True)
        self.dataset, self.root, self.classes = dataset, Path(root), tuple(classes)
        self.splits, self.dropped = tuple(splits), (_NO_DROPS if dropped is None else dropped)
        self.fingerprint = fingerprint_of(self._frame, self.classes)
        self.lineage = (*history, (self.fingerprint, note))     # ((指纹, 说明), …)，最后一项是自己
        self._hash_by_path = dict(zip(self._frame["path"], self._frame[HASH_COLUMN]))
        self._memo: dict[str, pd.DataFrame] = {}

    @classmethod
    def create(cls, table: pd.DataFrame, *, dataset: str, root: Path, classes: Sequence[str]) -> "Snapshot":
        hashes = [hash_file(Path(root) / p) for p in table["path"]]
        return cls(table.assign(**{HASH_COLUMN: hashes}), dataset=dataset, root=root, classes=classes,
                note="扫描原始数据")

    @property
    def frame(self) -> pd.DataFrame:
        return self._frame.copy(deep=False)        # 浅拷贝 + pandas 3 写时复制：改副本改不到快照

    def part(self, split: str) -> pd.DataFrame:
        if split not in self.splits:
            raise KeyError(f"快照 {self.fingerprint} 里没有 {split!r}（有：{list(self.splits) or '未划分'}）")
        return self._frame[self._frame["split"] == split].reset_index(drop=True)

    def class_counts(self, frame: pd.DataFrame | None = None) -> pd.Series:
        """每类多少张，按类别表的顺序，没出现的补 0（类别不认识的行不计入）。"""
        frame = self._frame if frame is None else frame
        return frame["class_name"].value_counts().reindex(list(self.classes), fill_value=0)

    def read_bytes(self, path: str) -> bytes:
        if path not in self._hash_by_path:
            raise KeyError(f"{path} 不在快照 {self.fingerprint} 里")
        data = (self.root / path).read_bytes()
        if hash_bytes(data) != self._hash_by_path[path]:
            raise SnapshotIntegrityError(
                f"{path} 的内容和快照 {self.fingerprint} 记录的不一致（快照之后被改过），请重新扫描")
        return data

    def open_image(self, path: str) -> Image.Image:
        image = Image.open(io.BytesIO(self.read_bytes(path)))
        image.load()
        return image

    def memo(self, name: str, compute: Callable[["Snapshot"], pd.DataFrame]) -> pd.DataFrame:
        """快照不可变，由它算出来的表（必须有 path 列）只算一次；派生快照按行继承，不用重算。"""
        if name not in self._memo:
            self._memo[name] = compute(self)
        return self._memo[name].copy(deep=False)

    def verify_unchanged(self) -> None:
        """重算指纹兜底：有代码绕过 .frame 改了内部的表，就立刻报错。"""
        if fingerprint_of(self._frame, self.classes) != self.fingerprint:
            raise SnapshotIntegrityError(f"快照 {self.fingerprint} 在使用过程中被修改了")

    def derive(self, frame: pd.DataFrame, note: str, *, splits: Sequence[str] = (),
               dropped: pd.DataFrame | None = None) -> "Snapshot":
        """新快照：沿用类别表、root；lineage 接在自己后面；splits / dropped 不传就沿用。"""
        child = Snapshot(frame, dataset=self.dataset, root=self.root, classes=self.classes, note=note,
                        history=self.lineage, splits=splits or self.splits,
                        dropped=self.dropped if dropped is None else dropped)
        for name, table in self._memo.items():          # 同一批字节算出的结果，删行后依然成立
            child._memo[name] = table[table["path"].isin(child._hash_by_path)]
        return child

    def __len__(self) -> int:
        return len(self._frame)

    def __repr__(self) -> str:
        return f"Snapshot({self.dataset!r}, {len(self)} 行, 指纹 {self.fingerprint})"

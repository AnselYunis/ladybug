# 文件：src/ladybug/infer/truth.py
# 作用：顺手核对。输入的图如果就是数据集里登记过的那张，从快照里查出它的真实类别和所属的份。
#       不靠文件名猜（Cr_12.bmp 的前缀是 NEU 的知识，换个数据集就不成立）；查的是 prepare 的产物。

from pathlib import Path

from ladybug.data.snapshot import Snapshot

__all__ = ["TruthLookup"]


class TruthLookup:
    def __init__(self, snap: Snapshot, source: str):
        source = Path(source)
        self.base = (source if source.is_dir() else source.parent).resolve()
        self.root = snap.root.resolve()
        frame = snap.frame
        self.rows = dict(zip(frame["path"], zip(frame["class_name"], frame["split"], strict=False), strict=False))

    def __call__(self, filename: str | None) -> tuple[str, str] | None:
        """(真实类别, 所属的份)；不是数据集里登记过的图（摄像头、别处的图）返回 None。"""
        if not filename:
            return None
        return self.by_path(self.base / filename)

    def by_path(self, path: str | Path) -> tuple[str, str] | None:
        """按完整路径查。多张图来自不同文件夹时（图形界面里多选）用这个，不依赖 base。"""
        try:
            key = Path(path).resolve().relative_to(self.root).as_posix()
        except ValueError:
            return None
        return self.rows.get(key)

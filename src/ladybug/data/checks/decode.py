# -*- coding: utf-8 -*-
# 文件：src/ladybug/data/checks/decode.py
# 作用：把快照里的每张图完整解码一遍，得到 宽 / 高 / 颜色模式 / 能否解码。
#       三项图像检查共用这一次结果（存在快照的 memo 里），整个数据集只解码一遍。

import io

import pandas as pd
from PIL import Image, UnidentifiedImageError

from ladybug.data.snapshot import Snapshot

__all__ = ["image_info"]


def _decode_all(snap: Snapshot) -> pd.DataFrame:
    rows = []
    for path in snap.frame["path"]:
        data = snap.read_bytes(path)        # 内容和快照对不上会抛 SnapshotIntegrityError，不算“坏图”
        try:
            with Image.open(io.BytesIO(data)) as image:
                image.load()                # open 只读文件头；load 才会发现被截断的文件
                rows.append((path, image.width, image.height, image.mode, ""))
        except UnidentifiedImageError:      # PIL 的原消息里有内存地址，换成人话
            rows.append((path, 0, 0, "", "不是能识别的图像格式"))
        except Exception as e:
            rows.append((path, 0, 0, "", f"{type(e).__name__}: {e}"))
    return pd.DataFrame(rows, columns=["path", "width", "height", "mode", "error"])


def image_info(snap: Snapshot) -> pd.DataFrame:
    """每张图的 width / height / mode / error（error 为空字符串 = 正常）。"""
    return snap.memo("image_info", _decode_all)

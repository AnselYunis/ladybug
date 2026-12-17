# -*- coding: utf-8 -*-
# 文件：src/ladybug/data/stats.py
# 作用：归一化用的像素均值、标准差（0～1 尺度）。

import numpy as np

from ladybug.data.snapshot import Snapshot

__all__ = ["channel_mean_std"]

_MODE = {1: "L", 3: "RGB"}


def channel_mean_std(snap: Snapshot, split: str = "train", channels: int = 1) -> tuple[list[float], list[float]]:
    """每个通道的均值和标准差。

    - 只用训练集：验证 / 测试集的信息不能“漏”进预处理；
    - 逐像素累加（和、平方和、个数），图片大小不一也算得对。旧版取“每张图均值的平均”，
        只有所有图一样大时才等于整体均值；
    - 读图走 snap.open_image：读到的一定是快照记录的那份数据。
    """
    total, total_sq, count = np.zeros(channels), np.zeros(channels), 0
    for path in snap.part(split)["path"]:
        image = snap.open_image(path).convert(_MODE[channels])
        pixels = np.asarray(image, dtype=np.float64).reshape(-1, channels) / 255.0
        total += pixels.sum(axis=0)
        total_sq += (pixels ** 2).sum(axis=0)
        count += pixels.shape[0]
    if count == 0:
        raise ValueError(f"{split} 里没有图，算不了均值和标准差")
    mean = total / count
    std = np.sqrt(np.maximum(total_sq / count - mean ** 2, 0.0))     # 方差 = 平方的均值 − 均值的平方
    if flat := [i for i, s in enumerate(std) if s < 1e-6]:
        raise ValueError(f"{split} 的第 {flat} 个通道（从 0 数）整份是同一个值，标准差为 0：归一化会除以零。"
                        f"先用 image_mode 检查颜色模式，再确认是不是把灰度图存成了三通道")
    return [round(float(m), 6) for m in mean], [round(float(s), 6) for s in std]

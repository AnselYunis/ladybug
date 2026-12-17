#!/usr/bin/env python
# @File       : resolution.py
# @Path       : ladybug/src/ladybug/data/checks/resolution.py
# @Project    : ladybug
# @Description: 本组新增的检查项：短边太小（min_short_side）
#
# 为什么加这一项：本数据集的尺寸很不统一——Closeup 中位数 217px，Far 中位数 766px，
# 最小的 Closeup 只有 48×48。缩放到 96/224 时，48×48 会被放大成糊图，模型只能靠颜色蒙，
# 这类样本在训练集里是噪声、在测试集里是冤枉分。steel-defect 的 image_size 只查"是否等于某个固定尺寸"，
# 对尺寸不统一的数据集只能刷屏警告，所以换成"短边不得小于 N"。
#
# 加一项检查的代价（答辩会问）：新增本文件 + 在 datasets.yaml 的 checks 里写一行，别的代码不用改。

from collections.abc import Iterator

from ladybug.data.checks.decode import image_info
from ladybug.data.checks.findings import Finding, info, preview, warning
from ladybug.data.checks.registry import register_check
from ladybug.data.snapshot import Snapshot


@register_check("min_short_side")
def min_short_side(snap: Snapshot, min_side: int = 64) -> Iterator[Finding]:
    """短边不小于 min_side（太小的图放大后是糊图，训练时学不到纹理）"""
    info_frame = image_info(snap)
    info_frame = info_frame[info_frame["error"] == ""]          # 读不了的图由 image_readable 负责
    short = info_frame[["width", "height"]].min(axis=1)
    small = info_frame[short < min_side]
    tallest = int(short.max()) if len(short) else 0
    yield info(f"短边最小 {int(short.min()) if len(short) else 0}px，最大 {tallest}px，"
               f"中位数 {int(short.median()) if len(short) else 0}px（阈值 {min_side}px）")
    if len(small):
        examples = [f"{p}（{w}×{h}）" for p, w, h in zip(small["path"], small["width"], small["height"])]
        yield warning(f"{len(small)} 张图短边小于 {min_side}px：{preview(examples, 3)}", paths=small["path"])

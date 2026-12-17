# -*- coding: utf-8 -*-
# 文件：src/ladybug/data/checks/image.py
# 作用：图像层面的三项检查。都用 decode.image_info —— 整个数据集只解码一遍。

from collections.abc import Iterator

from ladybug.data.checks.decode import image_info
from ladybug.data.checks.findings import Finding, error, preview, warning
from ladybug.data.checks.registry import register_check
from ladybug.data.snapshot import Snapshot


@register_check("image_readable")
def image_readable(snap: Snapshot) -> Iterator[Finding]:
    """每张图都能完整解码（损坏、截断、扩展名是图片其实不是，都算读不了）"""
    info = image_info(snap)
    bad = info[info["error"] != ""]
    if len(bad):
        examples = [f"{p}（{e}）" for p, e in zip(bad["path"], bad["error"])]
        yield error(f"{len(bad)} 张图无法解码：{preview(examples, 2)}", paths=bad["path"])


@register_check("image_size")
def image_size(snap: Snapshot, width: int, height: int) -> Iterator[Finding]:
    """图像尺寸应为 width×height（不一致的图训练前会被缩放，一般只需提醒）"""
    info = image_info(snap)
    info = info[info["error"] == ""]                   # 读不了的图由 image_readable 负责
    wrong = info[(info["width"] != width) | (info["height"] != height)]
    if len(wrong):
        sizes = wrong.groupby(["width", "height"]).size()
        actual = "，".join(f"{w}×{h} 有 {n} 张" for (w, h), n in sizes.items())
        yield warning(f"{len(wrong)} 张图不是 {width}×{height}（{actual}）：{preview(wrong['path'])}",
                    paths=wrong["path"])


@register_check("image_mode")
def image_mode(snap: Snapshot, modes: tuple[str, ...] = ("L",)) -> Iterator[Finding]:
    """颜色模式应在 modes 之中（L = 8 位灰度，RGB = 彩色，P = 调色板）"""
    info = image_info(snap)
    info = info[info["error"] == ""]
    wrong = info[~info["mode"].isin(modes)]
    if len(wrong):
        actual = "，".join(f"{m} 有 {n} 张" for m, n in wrong["mode"].value_counts().items())
        yield warning(f"{len(wrong)} 张图的颜色模式不在 {list(modes)} 中（{actual}）：{preview(wrong['path'])}",
                    paths=wrong["path"])

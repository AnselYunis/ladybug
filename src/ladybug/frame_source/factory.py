# 文件：src/ladybug/frame_source/factory.py
# 作用：对外的唯一入口 create_frame_source —— 给字符串或配置对象，拿回一个源。
#
# 它很薄：字符串交给 build_from_string，配置交给 build_from_config，然后设好 stride，
# 需要的话再套上后台线程包装器。
# “认哪种源”的知识不在这里，在各个源自己登记的规则里——所以加新源永远不用改这个文件。

from __future__ import annotations

from .core.base import FrameSource
from .core.config import SourceConfig
from .core.registry import build_from_config, build_from_string
from .wrappers.threaded import ThreadedSource


def create_frame_source(source: str | SourceConfig, *, stride: int = 1, threaded: bool = False) -> FrameSource:
    """
        create_frame_source("0")                        # 0 号摄像头
        create_frame_source("data/a.mp4", stride=5)     # 视频，每 5 帧取 1 帧
        create_frame_source("data/raw/Dataset")         # 图片文件夹
        create_frame_source("0", threaded=True)         # 后台线程读帧（摄像头、网络流推荐）
        create_frame_source(CameraConfig(fps=60))       # 硬件参数要细调时，传配置对象

    返回的源还没打开：配合 with 使用。
    """
    if isinstance(source, SourceConfig):
        src = build_from_config(source)
    elif isinstance(source, str):
        src = build_from_string(source)
    else:
        raise TypeError(f"source 应该是字符串或配置对象，收到 {type(source).__name__}")
    if stride != 1:
        src.set_stride(stride)
    if threaded:
        src = ThreadedSource(src)
    return src

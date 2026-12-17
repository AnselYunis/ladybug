# 文件：src/ladybug/frame_source/core/types.py
# 作用：frame_source 的“数据长什么样”——一帧（Frame）、一帧的说明（FrameInfo）、
#       内置的源类型（SourceType），以及本模块自己的扩展名表。
#
# 这一层不做任何事情，只定义数据。后面所有文件都要用它，所以最先写。
# 原设计：雨霓同学 / Matri（ODPlatform）；本版为课程修订版，修改点见讲义“复盘”一章。

from __future__ import annotations  # 让 “str | None” 这类写法在旧版本 Python 里也能用

from dataclasses import dataclass, field
from enum import StrEnum

import numpy as np


class SourceType(StrEnum):
    """内置的输入源类型。

    继承 str：枚举成员本身就是字符串，写日志、存 json 都方便，
    而且 SourceType.CAMERA == "camera" 成立。
    第三方的源（比如深度相机）不必往这里加成员，在 FrameInfo 里写自己的字符串即可。
    """

    CAMERA = "camera"
    VIDEO = "video"
    IMAGE = "image"
    IMAGE_FOLDER = "image_folder"
    IMAGE_LIST = "image_list"  # 任意挑选的多张图片（可以来自不同文件夹）


# ---------------- 本模块自己的常量（不引用宿主项目的任何东西） ----------------
# frozenset：不可修改的集合，防止别处误改；查“在不在里面”很快。
IMAGE_EXTENSIONS: frozenset[str] = frozenset({".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"})
VIDEO_EXTENSIONS: frozenset[str] = frozenset({".mp4", ".avi", ".mov", ".mkv", ".flv", ".wmv", ".webm"})
STREAM_SCHEMES: tuple[str, ...] = ("rtsp://", "rtmp://", "http://", "https://")


def is_stream_url(text: str) -> bool:
    """是不是网络流地址（rtsp / rtmp / http / https）。全模块只用这一个函数判断。"""
    return text.lower().startswith(STREAM_SCHEMES)


@dataclass(frozen=True)
class CameraIntrinsics:
    """相机内参（为深度、双目相机预留；普通彩色源不填）。

    fx, fy：焦距（像素）；cx, cy：主点（像素）；
    depth_scale：深度原始值 × 它 = 米；baseline：双目基线（米）。
    """

    fx: float
    fy: float
    cx: float
    cy: float
    depth_scale: float = 1.0
    baseline: float | None = None


@dataclass(frozen=True)
class FrameInfo:
    """一帧的说明书（frozen：生成后不能改，谁拿到都放心）。

    width / height : 图片尺寸
    source_type    : 来自哪种源；内置源填 SourceType，第三方源可以填自己的字符串
    source         : 输入源标识，例如 "data/a.mp4"、"camera:0"
    frame_index    : 源帧号。用 stride=N 跳着取时是 0, N, 2N…（保留原始编号，方便对照）
    total_frames   : 总帧数；摄像头、网络流不知道总数，是 None
    timestamp      : 时间（秒）。摄像头 = 打开后过了多久；视频 = 在视频里的位置；图片 = 0
    fps            : 帧率；不知道就是 None
    filename       : 文件名；只有图片、文件夹、本地视频有，摄像头和网络流是 None
    """

    width: int
    height: int
    source_type: str
    source: str
    frame_index: int = 0
    total_frames: int | None = None
    timestamp: float = 0.0
    fps: float | None = None
    filename: str | None = None

    @property
    def resolution(self) -> tuple[int, int]:
        return (self.width, self.height)


@dataclass
class Frame:
    """一帧 = 一张主图 + 说明书，外加为多模态相机预留的几个可选位置。

    image      : 主图。彩色源是 BGR 格式的 numpy 数组（OpenCV 的标准格式）
    info       : FrameInfo
    depth      : 深度图（深度相机才有），彩色源是 None
    aux        : 其他平面，例如双目相机的右目 {"right": 图}，彩色源是空字典
    intrinsics : 相机内参，没有标定的源是 None

    注意：为了快，image 是“原样交出”的，不复制。要在上面画东西或者长期保存，先 .copy()。
    """

    image: np.ndarray
    info: FrameInfo
    depth: np.ndarray | None = None
    aux: dict[str, np.ndarray] = field(default_factory=dict)  # 默认值是可变对象时必须这样写
    intrinsics: CameraIntrinsics | None = None

    @property
    def has_depth(self) -> bool:
        return self.depth is not None

    # 少写一层 .info 的便捷属性
    @property
    def width(self) -> int:
        return self.info.width

    @property
    def height(self) -> int:
        return self.info.height


if __name__ == "__main__":
    # 自检：uv run python -m ladybug.frame_source.core.types
    img = np.zeros((200, 300, 3), dtype=np.uint8)
    info = FrameInfo(width=300, height=200, source_type=SourceType.IMAGE, source="demo.bmp", filename="demo.bmp")
    frame = Frame(image=img, info=info)
    print(
        "尺寸:", frame.width, "x", frame.height, "| 来源:", frame.info.source_type.value, "| 有深度吗:", frame.has_depth
    )
    print("SourceType.CAMERA == 'camera' :", SourceType.CAMERA == "camera")
    print("rtsp 是网络流吗:", is_stream_url("rtsp://192.168.1.10/live"), "| a.mp4 是吗:", is_stream_url("a.mp4"))
    try:
        info.width = 1  # frozen：不许改
    except Exception as e:
        print("FrameInfo 不能改:", type(e).__name__)

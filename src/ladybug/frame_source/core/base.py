# 文件：src/ladybug/frame_source/core/base.py
# 作用：FrameSource —— 所有输入源都要遵守的“协议”（抽象基类）。
#
# 调用方永远只这样用，不管背后是摄像头、视频还是文件夹：
#
#     with 某个源 as source:          # 进入：打开（打不开直接抛异常，说清原因）
#         for frame in source:        # 一帧一帧地取，取完自动结束
#             ...frame.image...
#                                     # 离开 with：自动关闭（出了异常也会关）
#
# 设计：“模板方法”。公共的 open / read / close 写在基类里，统一处理
#       “重新打开从头来、跳帧、重复关闭不出错”这些每个源都要做的事；
#       子类只需要实现下划线开头的 _open / _read / _close 三个“真正干活”的方法。
#       这样每个源的代码都很短，也不可能有哪个源忘了复位状态。

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from collections.abc import Iterator

from .config import SourceConfig
from .types import Frame

logger = logging.getLogger(__name__)


class SourceOpenError(RuntimeError):
    """打不开输入源。异常信息里写清楚原因和可以怎么办。"""


class FrameSource(ABC):
    def __init__(self, config: SourceConfig):
        self.config = config  # 配置（frozen，不会被改）；子类在 _open 里从这里取路径、参数
        self._stride = 1  # 每几帧取一帧；1 = 逐帧
        self._is_open = False
        self._fresh = True  # True：下一次 read 不需要先跳帧（刚打开、刚 seek 过）

    @property
    def identity(self) -> str:
        """给人看的源标识，例如 "camera:0"、"data/a.mp4"。"""
        return self.config.identity

    @property
    def is_open(self) -> bool:
        """现在是不是打开着（只读：外面只能看，不能改）。"""
        return self._is_open

    # ================= 子类必须实现的四个方法 =================
    @abstractmethod
    def _open(self) -> None:
        """真正打开资源。打不开就抛 SourceOpenError，并写清原因。"""

    @abstractmethod
    def _read(self) -> Frame | None:
        """读一帧。没有更多帧了返回 None。"""

    @abstractmethod
    def _close(self) -> None:
        """释放资源（摄像头、视频句柄……）。"""

    @abstractmethod
    def get_source_type(self) -> str:
        """是哪种源。内置源返回 SourceType 成员，第三方源可以返回自己的字符串。"""

    # ================= 子类可以选择覆盖的 =================
    def _skip(self, n: int) -> bool:
        """跳过 n 帧，返回“后面还有没有帧”。

        默认做法：真的读 n 帧然后扔掉（最慢，但对任何源都成立）。
        视频源会改成只解封装不解码的 grab()，文件夹源直接改下标——各用自己最快的办法。
        """
        for _ in range(n):
            if self._read() is None:
                return False
        return True

    @property
    def seekable(self) -> bool:
        """能不能跳到指定位置。默认不能；视频文件、文件夹覆盖为 True。"""
        return False

    def _seek(self, frame: int | None, time_sec: float | None) -> bool:
        return False

    @property
    def modalities(self) -> frozenset[str]:
        """这个源每帧能给出哪些平面。普通彩色源只有 {"image"}；深度相机会是 {"image", "depth"}。"""
        return frozenset({"image"})

    # ================= 公共方法（子类不要覆盖） =================
    def open(self) -> None:
        if self._is_open:  # 已经开着：先关掉，重新打开 = 从头开始
            self.close()
        self._fresh = True
        self._open()  # 打不开会在这里抛异常，下面这行不会执行
        self._is_open = True
        logger.debug(f"已打开输入源: {self.identity}")

    def read(self) -> Frame | None:
        if not self._is_open:
            raise SourceOpenError(f"输入源还没有打开: {self.identity}（请用 with，或先调用 open()）")
        if self._stride > 1 and not self._fresh:
            if not self._skip(self._stride - 1):
                return None
        self._fresh = False
        return self._read()

    def close(self) -> None:
        if self._is_open:  # 可以重复调用，第二次什么都不做
            self._close()
            self._is_open = False

    def seek(self, frame: int | None = None, time_sec: float | None = None) -> bool:
        """跳到第 frame 帧，或第 time_sec 秒。返回是否成功。"""
        if not self.seekable:
            logger.warning(f"{type(self).__name__} 不支持 seek")
            return False
        ok = self._seek(frame, time_sec)
        if ok:
            self._fresh = True  # 跳完以后的第一帧就是目标帧，不要再跳
        return ok

    def set_stride(self, stride: int) -> None:
        """之后每 stride 帧取 1 帧。可以在循环中途随时改。"""
        if isinstance(stride, bool) or not isinstance(stride, int) or stride < 1:
            raise ValueError(f"stride 必须是 ≥1 的整数，收到 {stride!r}")
        self._stride = stride

    @property
    def stride(self) -> int:
        return self._stride

    # ---- with 语句 ----
    # with 源 as source: 会先调用 __enter__，它的返回值就是 as 后面的 source
    def __enter__(self) -> FrameSource:
        self.open()
        return self

    # 离开 with（正常结束，或者里面出了异常）都会调用 __exit__；三个参数是异常的类型、对象、堆栈
    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()  # 不返回 True：with 里面的异常照常往外抛

    # ---- for 循环 ----
    # for frame in source: 先调用 iter(source) 拿到迭代器（就是 source 自己），
    # 然后反复调用 next()，直到 next() 抛出 StopIteration，循环结束
    def __iter__(self) -> Iterator[Frame]:
        return self

    def __next__(self) -> Frame:
        frame = self.read()
        if frame is None:  # 没有更多帧了
            raise StopIteration  # 告诉 for 循环：结束
        return frame

    def __repr__(self) -> str:
        """print(source) 时显示的样子，例如 <VideoSource data/a.mp4 打开>。"""
        state = "打开" if self._is_open else "关闭"
        return f"<{type(self).__name__} {self.identity} {state}>"


if __name__ == "__main__":
    # 自检：uv run python -m ladybug.frame_source.core.base
    # 写一个最小的源：从 n 倒数到 1，体会“子类只写三个下划线方法”。
    from dataclasses import dataclass

    import numpy as np

    from .types import FrameInfo

    @dataclass(frozen=True)
    class CountdownConfig(SourceConfig):
        n: int = 5

    class CountdownSource(FrameSource):
        def _open(self):
            self._left = self.config.n  # 打开时复位：重新打开就从头数

        def _read(self):
            if self._left == 0:
                return None
            idx = self.config.n - self._left
            self._left -= 1
            info = FrameInfo(width=1, height=1, source_type="countdown", source="demo", frame_index=idx)
            return Frame(image=np.zeros((1, 1, 3), np.uint8), info=info)

        def _close(self):
            pass

        def get_source_type(self):
            return "countdown"

    src = CountdownSource(CountdownConfig(n=7))
    with src:
        print("逐帧        :", [f.info.frame_index for f in src])
    src.set_stride(3)
    with src:  # 第二次 with：重新打开，从头开始
        print("stride=3    :", [f.info.frame_index for f in src])
    print("离开 with 后 :", src)
    try:
        src.read()
    except SourceOpenError as e:
        print("关闭后再读  :", e)

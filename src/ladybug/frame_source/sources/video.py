# 文件：src/ladybug/frame_source/sources/video.py
# 作用：视频源——本地视频文件，或 rtsp / rtmp / http(s) 网络流。
#
# 三个要点：
#   1. 跳帧用 cap.grab()：只取数据不解码，比 read() 后扔掉快好几倍；
#   2. 网络流“诚实”：不能 seek，没有总帧数；偶尔读失败先重试几次，不要一卡就结束；
#   3. 视频文件读失败 = 播完了，直接结束。

from __future__ import annotations

import logging
import math
import time
from pathlib import Path

import cv2

from ..core.base import FrameSource, SourceOpenError
from ..core.config import VideoConfig
from ..core.registry import register_source
from ..core.types import VIDEO_EXTENSIONS, Frame, FrameInfo, SourceType, is_stream_url

logger = logging.getLogger(__name__)


@register_source(
    VideoConfig,
    # 网络流地址，或者以视频扩展名结尾 → 归视频源
    str_matcher=lambda s: is_stream_url(s) or Path(s).suffix.lower() in VIDEO_EXTENSIONS,
    str_to_config=lambda s: VideoConfig(path=s),
)
class VideoSource(FrameSource):
    def _open(self) -> None:
        path = self.config.path
        self._is_stream = is_stream_url(path)  # rtsp:// 这类网址 → 网络流
        self._cap = cv2.VideoCapture(path)  # OpenCV 打开视频文件或网络流
        if not self._cap.isOpened():  # 打不开：先释放，再抛异常说明原因
            self._cap.release()
            what = (
                "网络流连不上（检查地址、网络、账号密码）" if self._is_stream else "视频打不开（文件损坏或编码不支持）"
            )
            raise SourceOpenError(f"{what}: {path}")

        fps = self._cap.get(cv2.CAP_PROP_FPS)  # 从视频文件头里读帧率
        # 有的视频没写帧率，读出来是 0 或 NaN：这时不要假装知道，记成 None
        self._fps = float(fps) if fps and fps > 0 and not math.isnan(fps) else None
        if self._fps is None:
            logger.warning(f"视频没有帧率信息，时间戳和按秒 seek 不可用: {path}")

        if self._is_stream:
            self._total = None  # 网络流没有“总帧数”
        else:
            n = int(self._cap.get(cv2.CAP_PROP_FRAME_COUNT))  # 文件头里记的总帧数
            self._total = n if n > 0 else None  # 读不出来（0 或负数）就记 None，不瞎编
        self._next_index = 0  # 下一帧的编号
        logger.info(f"视频已打开: {path}（帧率 {self._fps}，总帧数 {self._total}）")

    def _read(self) -> Frame | None:
        ok, img = self._cap.read()  # ok：是否读到；img：BGR 格式的 numpy 图
        failures = 0  # 连续失败了几次
        # 网络流偶尔会读失败（网络抖动），重试几次；本地文件读失败就是播完了
        while not ok and self._is_stream and failures < self.config.max_read_failures:
            failures += 1
            time.sleep(0.05)
            ok, img = self._cap.read()
        if not ok:  # 重试完还是失败（或者本地文件播完了）
            if self._is_stream:
                logger.warning(f"网络流连续 {failures} 次读取失败，结束: {self.config.path}")
            return None  # 返回 None = 告诉基类“没有更多帧了”

        idx = self._next_index  # 这一帧的编号
        self._next_index += 1
        h, w = img.shape[:2]  # shape 是 (高, 宽, 通道)
        info = FrameInfo(
            width=w,
            height=h,
            source_type=SourceType.VIDEO,
            source=self.identity,
            frame_index=idx,
            total_frames=self._total,
            timestamp=idx / self._fps if self._fps else 0.0,  # 在视频里的位置（秒）
            fps=self._fps,
            filename=None if self._is_stream else Path(self.config.path).name,
        )
        return Frame(image=img, info=info)

    def _skip(self, n: int) -> bool:
        """跳过 n 帧（stride 用）：只把数据取出来扔掉，不解码成图片，所以比 read() 快得多。"""
        for _ in range(n):
            if not self._cap.grab():  # grab：只取不解码，快
                return False  # 跳的过程中视频就结束了
            self._next_index += 1  # 跳过的帧也要计数，帧号才和原视频对得上
        return True

    def _close(self) -> None:
        self._cap.release()  # 释放视频文件 / 网络连接

    def get_source_type(self) -> str:
        return SourceType.VIDEO

    @property
    def seekable(self) -> bool:
        # 只有“已经打开的本地视频文件”能跳转；网络流不能，没打开时还不知道是什么，也算不能
        return not self._is_stream if self.is_open else False

    def _seek(self, frame: int | None, time_sec: float | None) -> bool:
        if frame is None and time_sec is None:
            logger.warning("seek 需要 frame 或 time_sec 二选一")
            return False
        if time_sec is not None:  # 按秒跳：先换算成帧号
            if self._fps is None:
                logger.warning("视频没有帧率信息，不能按秒 seek")
                return False
            frame = int(time_sec * self._fps)
        frame = max(0, frame)  # 负数当 0 处理
        # 注意：有些编码格式只能跳到最近的关键帧，位置可能有几帧误差
        if self._cap.set(cv2.CAP_PROP_POS_FRAMES, frame):
            self._next_index = frame
            return True
        return False


if __name__ == "__main__":
    # 自检：uv run python -m ladybug.frame_source.sources.video
    # 现场用 OpenCV 写一段 30 帧的小视频，再读回来。
    import tempfile

    import numpy as np

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    path = Path(tempfile.mkdtemp()) / "demo.mp4"
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 10, (160, 120))
    for i in range(30):
        writer.write(np.full((120, 160, 3), i * 8, np.uint8))
    writer.release()

    src = VideoSource(VideoConfig(path=str(path)))
    with src:
        frames = list(src)
        print(f"逐帧    : {len(frames)} 帧，最后一帧时间 {frames[-1].info.timestamp:.1f} 秒")
    src.set_stride(5)
    with src:
        print("stride=5:", [f.info.frame_index for f in src])
    src.set_stride(1)
    with src:
        src.seek(time_sec=2.0)
        print("seek 2 秒后第一帧:", next(iter(src)).info.frame_index)

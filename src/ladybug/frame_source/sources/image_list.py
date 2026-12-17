# 文件：src/ladybug/frame_source/sources/image_list.py
# 作用：任意多张图片（可以来自不同文件夹），按给定顺序逐张产出。
#
# 和文件夹源的区别：文件夹源自己去列目录；这里由调用方给出清单（图形界面里多选文件、拖进来一堆图时）。
# 帧号 frame_index = 在清单里的下标，坏图跳过但不重新编号，调用方可以用下标找回原始路径。

from __future__ import annotations

import logging
from pathlib import Path

from ..core.base import FrameSource
from ..core.config import ImageListConfig
from ..core.registry import register_source
from ..core.types import Frame, FrameInfo, SourceType
from .image import imread

logger = logging.getLogger(__name__)


@register_source(ImageListConfig)  # 没有字符串规则：一个字符串表达不了“多张图”
class ImageListSource(FrameSource):
    def _open(self) -> None:
        self._files = [Path(p) for p in self.config.paths]
        self._pos = 0
        logger.info(f"图片清单共 {len(self._files)} 张")

    def _read(self) -> Frame | None:
        while self._pos < len(self._files):
            idx = self._pos
            path = self._files[idx]
            self._pos += 1
            img = imread(path)
            if img is None:
                logger.warning(f"跳过无法读取的图片: {path}")
                continue
            h, w = img.shape[:2]
            info = FrameInfo(
                width=w,
                height=h,
                source_type=SourceType.IMAGE_LIST,
                source=self.identity,
                frame_index=idx,
                total_frames=len(self._files),
                filename=path.name,
            )
            return Frame(image=img, info=info)
        return None

    def _skip(self, n: int) -> bool:
        self._pos += n
        return self._pos < len(self._files)

    def _close(self) -> None:
        self._files = []

    def get_source_type(self) -> str:
        return SourceType.IMAGE_LIST

    @property
    def seekable(self) -> bool:
        return True

    def _seek(self, frame: int | None, time_sec: float | None) -> bool:
        if frame is None or not 0 <= frame < len(self._files):
            logger.warning(f"图片清单只支持按下标 seek(frame=N)，且 0 ≤ N < {len(self._files)}")
            return False
        self._pos = frame
        return True

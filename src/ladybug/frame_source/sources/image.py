# 文件：src/ladybug/frame_source/sources/image.py
# 作用：两种图片源。
#   ImageSource       单张图片：只产出一帧
#   ImageFolderSource 图片文件夹：按“自然顺序”逐张产出，坏图跳过
#
# 两者都登记了字符串规则（文件路径能“自证身份”）：
#   以图片扩展名结尾的字符串 → 单张图片；已存在的文件夹 → 图片文件夹

from __future__ import annotations

import logging
import re
from pathlib import Path

import cv2
import numpy as np

from ..core.base import FrameSource, SourceOpenError
from ..core.config import ImageConfig, ImageFolderConfig
from ..core.registry import register_source
from ..core.types import IMAGE_EXTENSIONS, Frame, FrameInfo, SourceType, is_stream_url

logger = logging.getLogger(__name__)


def imread(path) -> np.ndarray | None:
    """读一张图，返回 BGR 数组；读不出返回 None。

    不直接用 cv2.imread：它在 Windows 上遇到中文路径会悄悄返回 None。
    先用 numpy 把文件按字节读进来，再交给 cv2.imdecode 解码，就没有这个问题。
    """
    try:
        data = np.fromfile(str(path), dtype=np.uint8)  # 把整个文件按字节读进来（一个一维数组）
    except OSError:  # 文件不存在、没权限……
        return None
    if data.size == 0:  # 空文件
        return None
    return cv2.imdecode(data, cv2.IMREAD_COLOR)  # IMREAD_COLOR：灰度图也统一成 3 通道 BGR


def natural_key(path: Path) -> list:
    """自然排序的“钥匙”：把路径里的数字当数字比。

    普通排序：Cr_1, Cr_10, Cr_2   （按字符比较，"1" < "2"，所以 10 排在 2 前面）
    自然排序：Cr_1, Cr_2, Cr_10   （人期望的顺序；对“视频抽出来的帧”尤其重要）

    用整条相对路径（as_posix()）而不是只看文件名：递归读子文件夹时，文件名会重复。
    """
    # re.split(r"(\d+)", "Cr_10.bmp") → ["Cr_", "10", ".bmp"]：把数字段单独切出来；
    # 数字段转成 int 比大小，其余转小写比大小。Python 比较列表时逐个元素比
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", path.as_posix())]


@register_source(
    ImageConfig,
    # 不是网址、并且以图片扩展名结尾 → 归单张图片
    str_matcher=lambda s: (not is_stream_url(s)) and Path(s).suffix.lower() in IMAGE_EXTENSIONS,
    str_to_config=lambda s: ImageConfig(path=s),
)
class ImageSource(FrameSource):
    """单张图片。读一次就结束。"""

    def _open(self) -> None:
        self._image = imread(self.config.path)  # 打开时就把图读进来
        if self._image is None:
            raise SourceOpenError(f"无法解码图片（文件损坏或格式不支持）: {self.config.path}")
        self._done = False  # 还没交出过这一帧

    def _read(self) -> Frame | None:
        if self._done:  # 已经交出过了：单张图只有一帧
            return None
        self._done = True
        h, w = self._image.shape[:2]
        info = FrameInfo(
            width=w,
            height=h,
            source_type=SourceType.IMAGE,
            source=self.identity,
            frame_index=0,
            total_frames=1,
            filename=Path(self.config.path).name,
        )
        return Frame(image=self._image, info=info)

    def _close(self) -> None:
        self._image = None  # 丢掉图片引用，内存可以回收

    def get_source_type(self) -> str:
        return SourceType.IMAGE


@register_source(
    ImageFolderConfig,
    str_matcher=lambda s: Path(s).is_dir(),  # 已存在的文件夹 → 归文件夹源
    str_to_config=lambda s: ImageFolderConfig(path=s),
)
class ImageFolderSource(FrameSource):
    """图片文件夹。按自然顺序逐张产出；读不出的坏图跳过并警告。"""

    def _open(self) -> None:
        self._folder = Path(self.config.path)
        # recursive：连子文件夹一起读（本组数据是 <物种>/<类型>/*.jpg 两层）；
        # 只留扩展名是图片的文件；按“相对路径”自然排序，这样不同子文件夹里的帧也有稳定顺序。
        walker = self._folder.rglob("*") if self.config.recursive else self._folder.iterdir()
        self._files = sorted(
            (p for p in walker if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS),
            key=lambda p: natural_key(p.relative_to(self._folder)),
        )
        if not self._files:
            scope = "（含子文件夹）" if self.config.recursive else ""
            raise SourceOpenError(
                f"文件夹{scope}里没有图片: {self._folder}（支持的扩展名: {sorted(IMAGE_EXTENSIONS)}）"
            )
        self._pos = 0  # 下一张要读的下标
        logger.info(f"文件夹共 {len(self._files)} 张图片: {self._folder}")

    def _read(self) -> Frame | None:
        # 用 while 而不是 if：遇到坏图就跳过，接着读下一张，直到读到一张好图或者读完
        while self._pos < len(self._files):
            idx = self._pos  # 这张图在列表里的下标，就是它的帧号
            path = self._files[idx]
            self._pos += 1  # 先挪到下一张，坏图 continue 时也不会原地打转
            img = imread(path)
            if img is None:
                logger.warning(f"跳过无法读取的图片: {path}")
                continue
            h, w = img.shape[:2]
            # filename 记“相对输入文件夹的路径”：递归读子文件夹时只留文件名会分不清是哪一张，
            # 而且下游（按快照核对真实类别）要拿它拼回完整路径
            info = FrameInfo(
                width=w,
                height=h,
                source_type=SourceType.IMAGE_FOLDER,
                source=self.identity,
                frame_index=idx,
                total_frames=len(self._files),
                filename=path.relative_to(self._folder).as_posix(),
            )
            return Frame(image=img, info=info)
        return None  # 整个列表读完了

    def _skip(self, n: int) -> bool:
        self._pos += n  # 文件夹跳帧：改一下下标就行，不用真的读图
        return self._pos < len(self._files)

    def _close(self) -> None:
        self._files = []  # 清空文件列表；下次 open 会重新列

    def get_source_type(self) -> str:
        return SourceType.IMAGE_FOLDER

    @property
    def seekable(self) -> bool:
        return True

    def _seek(self, frame: int | None, time_sec: float | None) -> bool:
        if frame is None or not 0 <= frame < len(self._files):
            logger.warning(f"文件夹只支持按下标 seek(frame=N)，且 0 ≤ N < {len(self._files)}")
            return False
        self._pos = frame
        return True


if __name__ == "__main__":
    # 自检：uv run python -m ladybug.frame_source.sources.image
    # 临时造一个小文件夹：三张图（编号 1、2、10）、一张坏图、一个不是图片的文件。
    import tempfile

    from ..core.registry import build_from_string, list_sources

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    print("已注册:", list_sources())

    tmp = Path(tempfile.mkdtemp(prefix="中文路径_"))  # 故意带中文，验证 imread 的写法
    for n in (1, 2, 10):
        cv2.imencode(".bmp", np.full((40, 60), n * 20, np.uint8))[1].tofile(str(tmp / f"Cr_{n}.bmp"))
    (tmp / "Cr_5.bmp").write_bytes(b"not an image")  # 一张坏图
    (tmp / "readme.txt").write_text("不是图片")  # 不是图片的文件

    with build_from_string(str(tmp / "Cr_1.bmp")) as src:
        print("单张图  :", [(f.info.filename, f.image.shape) for f in src])
    with build_from_string(str(tmp)) as src:
        print("文件夹  :", [f.info.filename for f in src], "← 自然顺序，坏图被跳过")
    src = build_from_string(str(tmp))
    src.set_stride(2)
    with src:
        print("stride=2:", [f.info.frame_index for f in src])

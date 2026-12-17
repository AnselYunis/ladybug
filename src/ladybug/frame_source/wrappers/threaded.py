# 文件：src/ladybug/frame_source/wrappers/threaded.py
# 作用：ThreadedSource —— 把任意一个源的“读帧”放到后台线程里做。
#
# 为什么需要？
#   普通循环是“读一帧 → 处理 → 再读下一帧”，处理慢了，读帧也跟着慢。
#   对摄像头、网络流来说，读慢了画面就会越积越旧（延迟越来越大）。
#   放到后台线程：后台一直读，主循环每次拿“现在”的画面。
#
# 两种缓冲策略（按源的类型自动选，也可以手动指定）：
#   只要最新帧（drop_old=True） 实时源（摄像头、网络流）：队列只留 1 帧，来了新的就扔掉旧的
#   一帧不丢  （drop_old=False）文件类源（视频文件、文件夹、图片）：有界队列，满了后台就等
#
# 和原讲义版相比修了三个问题（都实际复现过）：
#   1. 后台线程里抛异常，主循环会永远卡住 → 现在异常会被带回主线程，在 read() 里抛出
#   2. 默认“只要最新帧”，用在文件夹、视频上会悄悄丢帧 → 现在按源的类型选策略，文件类默认一帧不丢
#   3. 读完以后要白等一个超时周期才结束 → 现在后台读完会放一个“结束标记”，主循环立刻知道
#
# 用法：
#   with ThreadedSource(create_frame_source("0")) as source:      # 或 create_frame_source("0", threaded=True)
#       for frame in source: ...

from __future__ import annotations

import logging
import queue
import threading

from ..core.base import FrameSource
from ..core.types import Frame, SourceType, is_stream_url

logger = logging.getLogger(__name__)

_END = object()  # “结束标记”：后台读完（或出错）后放进队列，告诉主循环“没有更多了”


class SourceReadError(RuntimeError):
    """后台读帧时出错。原始异常保存在 __cause__ 里。"""


def _is_realtime(source: FrameSource) -> bool:
    """实时源：摄像头，或者网址形式的视频流。"""
    if source.get_source_type() == SourceType.CAMERA:
        return True
    return is_stream_url(getattr(source.config, "path", ""))


class ThreadedSource(FrameSource):
    """后台线程读帧的包装器。它本身也是一个 FrameSource，所以用法和普通源完全一样。"""

    def __init__(
        self,
        inner: FrameSource,
        *,
        drop_old: bool | None = None,
        queue_size: int = 8,
        read_timeout: float | None = 10.0,
    ):
        """
        inner        : 被包装的源（还没打开的）
        drop_old     : True = 只要最新帧；False = 一帧不丢；None = 按 inner 的类型自动选
        queue_size   : 一帧不丢时队列最多攒几帧（攒满了后台就等，不会无限占内存）
        read_timeout : 主循环最多等多少秒拿不到新帧就报错（None = 一直等）
        """
        super().__init__(inner.config)  # 借用 inner 的配置：identity 等信息和 inner 一致
        self.inner = inner
        # 没指定策略就按类型选：实时源只要最新帧，文件类一帧不丢（修复 2）
        self.drop_old = _is_realtime(inner) if drop_old is None else drop_old
        self._queue_size = 1 if self.drop_old else max(1, queue_size)  # 只要最新 → 队列只放 1 帧
        self.read_timeout = read_timeout
        self._thread: threading.Thread | None = None  # 后台线程，open 时才创建

    # ---------------- 后台线程 ----------------
    def _worker(self) -> None:
        """后台线程执行的函数：一直读帧、放进队列，直到读完、出错或者被要求停止。"""
        try:
            while not self._stop.is_set():  # 主线程调用 close() 时会设置 _stop
                frame = self.inner.read()
                if frame is None:  # 读完了
                    break
                self._put(frame)
        except Exception as e:  # 修复 1：异常不能让线程悄悄死掉
            self._error = e
        finally:
            self._put(_END, final=True)  # 修复 3：一定放一个结束标记

    def _put(self, item, final: bool = False) -> None:
        if self.drop_old:
            # 只要最新：满了就扔掉最旧的那一帧，再放进去（只有这一个线程往里放，所以不会抢）。
            # 实时源结束时，结束标记也会挤掉还没被取走的最后一帧——实时画面断了，少这一帧无所谓。
            while True:
                try:
                    self._queue.put_nowait(item)
                    return
                except queue.Full:
                    try:
                        self._queue.get_nowait()
                    except queue.Empty:
                        pass
        else:
            # 一帧不丢：满了就等主循环取走；等的时候每 0.1 秒看一眼是不是已经被要求停止
            while not self._stop.is_set():
                try:
                    self._queue.put(item, timeout=0.1)
                    return
                except queue.Full:
                    continue
            if final:  # 已经要求停止：结束标记也不必送了
                return

    # ---------------- FrameSource 的三个方法 ----------------
    def _open(self) -> None:
        self.inner.open()  # 打不开会抛 SourceOpenError，原样往外传
        # 线程安全的队列：后台线程往里放、主线程往外拿，不需要自己加锁
        self._queue: queue.Queue = queue.Queue(maxsize=self._queue_size)
        self._stop = threading.Event()  # “请停止”信号：主线程 set()，后台线程检查 is_set()
        self._error: BaseException | None = None  # 后台出错时把异常存在这里
        # daemon=True：守护线程。万一忘了关，主程序退出时它也会跟着结束，不会让程序退不出去
        self._thread = threading.Thread(target=self._worker, name=f"frame-reader:{self.identity}", daemon=True)
        self._thread.start()  # 从这一刻起，后台开始读帧
        mode = "只要最新帧" if self.drop_old else "一帧不丢"
        logger.info(f"后台读帧已启动: {self.identity}（{mode}）")

    def _read(self) -> Frame | None:
        try:
            # 从队列拿一样东西：可能是一帧，也可能是结束标记；最多等 read_timeout 秒
            item = self._queue.get(timeout=self.read_timeout)
        except queue.Empty:
            raise SourceReadError(
                f"{self.read_timeout} 秒没有拿到新帧: {self.identity}（摄像头卡住了？可以调大 read_timeout）"
            ) from None
        if item is _END:  # is：判断是不是“同一个对象”，结束标记只有一个
            # 放回去：之后再调用 read() 也会立刻知道“结束了”，不会卡住
            try:
                self._queue.put_nowait(_END)
            except queue.Full:
                pass
            if self._error is not None:  # 是因为出错才结束的：把异常带回主线程（修复 1）
                err, self._error = self._error, None  # 取出来并清空，免得下次 read 又抛一遍
                # from err：新异常的 __cause__ 指向原始异常，报错堆栈里两层都能看到
                raise SourceReadError(f"后台读帧出错: {self.identity}：{err}") from err
            return None
        return item

    def _close(self) -> None:
        self._stop.set()  # 第一步：告诉后台线程“该停了”
        # 清空队列，让可能卡在 put() 上的后台线程尽快看到 stop
        while True:
            try:
                self._queue.get_nowait()
            except queue.Empty:
                break
        if self._thread is not None:
            self._thread.join(timeout=5.0)  # 等后台线程结束，最多等 5 秒
            if self._thread.is_alive():
                # 后台还卡在 inner.read() 里：这时强行释放摄像头可能导致崩溃，所以不释放，只报告
                logger.warning(f"后台读帧线程 5 秒内没有退出，暂不释放 {self.identity}（inner.read() 可能卡住了）")
                self._thread = None
                return
            self._thread = None
        self.inner.close()  # 后台确实停了，才安全地关闭被包装的源

    # ---------------- 和 inner 保持一致的信息 ----------------
    def get_source_type(self) -> str:
        return self.inner.get_source_type()

    @property
    def modalities(self) -> frozenset[str]:
        return self.inner.modalities

    def set_stride(self, stride: int) -> None:
        # 跳帧交给 inner 用它自己最快的办法做（视频 grab、文件夹改下标）；自己保持逐帧
        self.inner.set_stride(stride)

    @property
    def stride(self) -> int:
        return self.inner.stride

    # seekable 保持基类的 False：后台线程正在读的时候跳转，位置会乱（这是有意不支持的）


if __name__ == "__main__":
    # 自检：uv run python -m ladybug.frame_source.wrappers.threaded
    # 验证三处修复：不丢帧、异常会带回主线程、结束不白等。
    import tempfile
    import time
    from dataclasses import dataclass
    from pathlib import Path

    import cv2
    import numpy as np

    from ..core.config import ImageFolderConfig, SourceConfig
    from ..core.types import FrameInfo
    from ..sources.image import ImageFolderSource

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    folder = Path(tempfile.mkdtemp())
    for i in range(5):
        cv2.imencode(".png", np.full((32, 32, 3), i * 40, np.uint8))[1].tofile(str(folder / f"f_{i}.png"))

    t0 = time.perf_counter()
    with ThreadedSource(ImageFolderSource(ImageFolderConfig(path=str(folder)))) as src:
        names = [f.info.filename for f in src]
    print(f"文件夹 5 张 → 读到 {len(names)} 张（一帧不丢），结束用时 {time.perf_counter() - t0:.2f} 秒")

    @dataclass(frozen=True)
    class BoomConfig(SourceConfig):
        pass

    class BoomSource(FrameSource):  # 读第 3 帧时“驱动崩溃”
        def _open(self):
            self._i = 0

        def _read(self):
            self._i += 1
            if self._i == 3:
                raise OSError("模拟：相机驱动崩溃")
            info = FrameInfo(width=1, height=1, source_type="boom", source="boom", frame_index=self._i)
            return Frame(image=np.zeros((1, 1, 3), np.uint8), info=info)

        def _close(self):
            pass

        def get_source_type(self):
            return "boom"

    got = 0
    try:
        with ThreadedSource(BoomSource(BoomConfig())) as src:
            for _ in src:
                got += 1
    except SourceReadError as e:
        print(f"后台异常带回了主线程：读到 {got} 帧后报错 —— {e}")

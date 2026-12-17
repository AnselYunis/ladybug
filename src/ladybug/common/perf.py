# 文件：ladybug/common/perf.py
# 作用：性能记录工具——回答“慢在哪、有多快”。
#
#   Timer       计一段代码花了多久，自动写进日志。with 写法、装饰器写法都行。
#   StageTimer  一段循环里有好几步（取数据、前向、反向……），反复执行很多次，
#               它分别累计每一步的总耗时，最后出一张表：哪一步最费时间、平均多少毫秒。
#   FPSMeter    实时推理时算“每秒能处理几帧”（滑动平均，数字不会乱跳）。
#   gpu_memory_mb  显存峰值（没有显卡时返回 0）。
#
# 为什么要专门写个工具？
#   “训练好慢”这句话没法优化；“取数据占了 70% 时间”就知道该加 num_workers 了。
#   先量，再改——这是工程化最基本的习惯。

import functools
import logging
import time
from collections import defaultdict, deque
from collections.abc import Callable
from contextlib import contextmanager

from ladybug.common.text import ljust as _ljust  # 按屏幕宽度对齐（汉字占 2 格）
from ladybug.common.text import rjust as _rjust

_log = logging.getLogger(__name__)  # 名字是 ladybug.common.perf，会走根 logger 的 handler


def format_seconds(seconds: float) -> str:
    """把秒数变成人好读的写法：0.0123 → '12.3 ms'；75 → '1 分 15 秒'。"""
    if seconds < 1e-3:
        return f"{seconds * 1e6:.0f} µs"
    if seconds < 1:
        return f"{seconds * 1e3:.1f} ms"
    if seconds < 60:
        return f"{seconds:.2f} 秒"
    minutes, sec = divmod(seconds, 60)
    if minutes < 60:
        return f"{int(minutes)} 分 {sec:.0f} 秒"
    hours, minutes = divmod(minutes, 60)
    return f"{int(hours)} 小时 {int(minutes)} 分"


class Timer:
    """计时器。两种写法：

        with Timer("读取数据") as t:          # 写法一：包住一段代码
            ...
        print(t.seconds)                      # 结束后可以拿到秒数

        @Timer("划分数据集")                  # 写法二：装饰一个函数，每次调用都计时
        def split(...): ...

    结束时自动写一条日志：“读取数据 完成，耗时 1.23 秒”。
    """

    def __init__(self, name: str, logger: logging.Logger | None = None, level: int = logging.INFO) -> None:
        self.name = name
        self.logger = logger or _log
        self.level = level
        self.seconds: float = 0.0

    # ---- with 写法：进入时记下开始时间，退出时算差值 ----
    def __enter__(self) -> "Timer":
        # perf_counter 是专门用来计时的高精度时钟（不受系统改时间影响）
        self._start = time.perf_counter()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.seconds = time.perf_counter() - self._start
        status = "失败" if exc_type else "完成"  # 中途出错也会记录，方便排查
        self.logger.log(self.level, f"{self.name} {status}，耗时 {format_seconds(self.seconds)}")
        # 不 return True：出了错照常往外抛，计时器不吞异常

    # ---- 装饰器写法：把函数包一层，调用时用 with 计时 ----
    def __call__(self, func: Callable) -> Callable:
        @functools.wraps(func)  # 保留原函数的名字和说明文字
        def wrapper(*args, **kwargs):
            with Timer(self.name, self.logger, self.level):  # 每次调用新建一个，互不干扰
                return func(*args, **kwargs)

        return wrapper


class StageTimer:
    """分段累计计时：

        perf = StageTimer()
        for x, y in loader:
            with perf.stage("前向"):
                ...
            with perf.stage("反向"):
                ...
        perf.log_table(logger)          # 打印一张“每段耗时”表

    sync：可选，每段结束前先调用它。用 GPU 时传 torch.cuda.synchronize——
          GPU 是“异步”干活的，不等它干完就掐表，量到的时间是假的。
    """

    def __init__(self, sync: Callable[[], None] | None = None) -> None:
        self.sync = sync  # 用 GPU 时传 torch.cuda.synchronize
        self._total: dict[str, float] = defaultdict(float)  # 段名 → 累计秒数
        self._count: dict[str, int] = defaultdict(int)  # 段名 → 执行次数

    @contextmanager
    def stage(self, name: str):
        """with perf.stage("名字"): ... —— 把这一段的耗时累加到“名字”下面。"""
        start = time.perf_counter()
        try:
            yield
        finally:  # 就算中途报错也把已用时间记上
            if self.sync is not None:
                self.sync()
            self.add(name, time.perf_counter() - start)

    def add(self, name: str, seconds: float) -> None:
        """手动记一笔（有些时间不方便用 with 包，比如“等下一批数据”）。"""
        self._total[name] += seconds
        self._count[name] += 1

    def summary(self) -> list[dict]:
        """返回每段的统计，按总耗时从大到小排。每行：段名、次数、总秒数、平均毫秒、占比%。"""
        grand = sum(self._total.values()) or 1e-12  # 防止除以 0
        rows = []
        # key=self._total.get：按“每段的总秒数”排序；reverse=True：从大到小
        for name in sorted(self._total, key=self._total.get, reverse=True):
            total, count = self._total[name], self._count[name]
            rows.append(
                {
                    "stage": name,
                    "count": count,
                    "total_s": round(total, 3),
                    "mean_ms": round(total / count * 1000, 3),
                    "percent": round(total / grand * 100, 1),
                }
            )
        return rows

    def table(self) -> str:
        """把 summary() 排成一张文字表，直接写进日志。"""
        widths = (12, 8, 12, 12, 8)
        header = ("Stage", "count", "AllTime(s)", "AvgTime(ms)", "rate")
        lines = [
            _ljust(header[0], widths[0]) + "".join(_rjust(h, w) for h, w in zip(header[1:], widths[1:], strict=False))
        ]
        for r in self.summary():
            cells = (str(r["count"]), f"{r['total_s']:.3f}", f"{r['mean_ms']:.3f}", f"{r['percent']:.1f}%")
            lines.append(
                _ljust(r["stage"], widths[0]) + "".join(_rjust(c, w) for c, w in zip(cells, widths[1:], strict=False))
            )
        return "\n".join(lines)

    def log_table(self, logger: logging.Logger | None = None, title: str = "分段耗时") -> None:
        logger = logger or _log
        logger.info(f"{title}：\n{self.table()}")

    def reset(self) -> None:
        """清零，开始下一轮统计（比如每个 epoch 单独统计）。"""
        self._total.clear()
        self._count.clear()


class FPSMeter:
    """每秒帧数（FPS）。每处理完一帧调用一次 tick()，用最近 window 帧的平均值，读数更稳。"""

    def __init__(self, window: int = 30) -> None:
        # deque(maxlen=30)：长度固定为 30 的队列，放第 31 个时最早那个自动被挤掉
        self._times: deque = deque(maxlen=window)  # 只保留最近 window 个时间点

    def tick(self) -> float:
        """每处理完一帧调用一次：记下“现在”的时间。"""
        self._times.append(time.perf_counter())
        return self.fps

    @property  # @property：用的时候写 fps.fps，不用加括号
    def fps(self) -> float:
        if len(self._times) < 2:  # 至少要两个时间点才能算间隔
            return 0.0
        span = self._times[-1] - self._times[0]  # 最早一帧到最新一帧经过了多少秒
        # N 个时间点之间有 N-1 个间隔：帧数 ÷ 秒数 = 每秒帧数
        return (len(self._times) - 1) / span if span > 0 else 0.0


def gpu_memory_mb(reset: bool = False) -> float:
    """显存占用峰值（MB）。没装 torch 或没有 NVIDIA 显卡时返回 0。

    reset=True：读完把峰值清零，下一次读到的就是“这一段时间里”的峰值。
    """
    try:
        import torch  # 用到时才导入：本文件不强依赖 torch
    except ImportError:
        return 0.0
    if not torch.cuda.is_available():
        return 0.0
    mb = torch.cuda.max_memory_allocated() / 1024**2
    if reset:
        torch.cuda.reset_peak_memory_stats()
    return round(mb, 1)


if __name__ == "__main__":
    # 自检：uv run python -m ladybug.common.perf
    # 先装好日志，这样 Timer 的输出才看得见
    from ladybug.common.logger import get_logger
    from ladybug.common.paths import LOGGING_DIR

    logger = get_logger(LOGGING_DIR, log_type="perf_test", temp_log=True)

    # 注意：直接运行本文件时，本文件的 __name__ 是 "__main__"，不是 "ladybug.common.perf"，
    # 默认的 _log 不在项目名下、看不到输出，所以自测时把 logger 显式传进去。
    # 在别的模块里 import 使用时不需要传。
    with Timer("睡 0.2 秒", logger):
        time.sleep(0.2)

    @Timer("装饰器写法", logger)
    def work():
        time.sleep(0.1)

    work()

    perf = StageTimer()
    fps = FPSMeter()
    for _ in range(20):
        with perf.stage("慢的一步"):
            time.sleep(0.010)
        with perf.stage("快的一步"):
            time.sleep(0.002)
        fps.tick()
    perf.log_table(logger)
    logger.info(f"FPS 约 {fps.fps:.1f}（理论值 1/0.012 ≈ 83，实际会略低）")
    logger.info(f"显存峰值 {gpu_memory_mb()} MB（没有显卡就是 0）")

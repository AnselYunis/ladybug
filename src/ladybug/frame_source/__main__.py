# 文件：src/ladybug/frame_source/__main__.py
# 作用：综合自检。uv run python -m ladybug.frame_source        （加 --camera 顺便测摄像头）
#
# 测五件事：
#   1. 注册表里有五个内置源（摄像头 / 单图 / 图片列表 / 文件夹 / 视频）；
#   2. 四种字符串各自被认成正确的源，stride / seek / 结束都正常；
#   3. 各种错误输入都当场报错、报得清楚；
#   4. 后台线程包装器：文件类不丢帧、后台出错能带回主线程；
#   5. 独立性：本模块的代码里没有一行 import 宿主项目（宿主项目的其他部分）。

import ast
import logging
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from ladybug.frame_source import (
    Frame,
    FrameInfo,
    FrameSource,
    SourceConfig,
    SourceOpenError,
    SourceReadError,
    SourceType,
    ThreadedSource,
    VideoSource,
    create_frame_source,
    list_sources,
)

# 自检脚本自己配一个最简单的日志输出：只显示 WARNING 及以上（frame_source 不依赖项目的 logger）
logging.basicConfig(level=logging.WARNING, format="  %(levelname)s %(name)s: %(message)s")
passed = failed = 0  # 通过、失败各几项


def check(name: str, ok: bool, detail: str = "") -> None:
    """记一项检查结果并打印：✓ 或 ✗，后面跟说明。"""
    global passed, failed  # 要修改函数外面的变量，必须先声明 global
    passed, failed = passed + ok, failed + (not ok)  # True 当 1、False 当 0 来加
    print(f"{'✓' if ok else '✗'} {name}" + (f"  —— {detail}" if detail else ""))


def raises(func, exc_type) -> str:
    """调用 func，期望它抛 exc_type；返回异常信息（没抛就返回空字符串）。"""
    try:
        func()
    except exc_type as e:
        return str(e)
    return ""


# ---------- 准备素材：临时文件夹里放图片和一段视频 ----------
# mkdtemp：在系统临时目录里建一个新文件夹（名字随机），不会弄乱项目
tmp = Path(tempfile.mkdtemp(prefix="fs_selftest_"))
folder = tmp / "imgs"
folder.mkdir()
for n in (1, 2, 10, 3):  # 故意乱序写入，检验“自然排序”
    # np.full：一张纯色图；imencode 编码成 png 字节；tofile 写文件（中文路径也没问题）
    cv2.imencode(".png", np.full((48, 64, 3), n * 20, np.uint8))[1].tofile(str(folder / f"f_{n}.png"))
video = tmp / "clip.mp4"
# 写一段 20 帧、每秒 10 帧、64×48 的小视频
writer = cv2.VideoWriter(str(video), cv2.VideoWriter_fourcc(*"mp4v"), 10, (64, 48))
for i in range(20):
    writer.write(np.full((48, 64, 3), i * 10, np.uint8))
writer.release()  # 一定要 release，视频文件才完整
(tmp / "empty").mkdir()  # 一个空文件夹，用来测“没有图片”的报错

# ---------- 1. 注册表 ----------
# list_sources() 返回 {配置类名: 源类名}，这里把五种内置源都写死，多一个少一个都算红。
_EXPECTED_SOURCES = {
    "CameraConfig": "CameraSource",
    "ImageConfig": "ImageSource",
    "ImageListConfig": "ImageListSource",
    "ImageFolderConfig": "ImageFolderSource",
    "VideoConfig": "VideoSource",
}
_registered = list_sources()
check(
    "五个内置源已注册",
    _registered == _EXPECTED_SOURCES,
    f"多出来的：{ {k: v for k, v in _registered.items() if _EXPECTED_SOURCES.get(k) != v} }；"
    f"缺的：{ {k: v for k, v in _EXPECTED_SOURCES.items() if _registered.get(k) != v} }",
)

# ---------- 2. 四种输入 ----------
with create_frame_source(str(folder / "f_1.png")) as src:
    frames = list(src)
check("单张图：产出 1 帧", len(frames) == 1 and src.get_source_type() == SourceType.IMAGE)

with create_frame_source(str(folder)) as src:
    names = [f.info.filename for f in src]
check("文件夹：自然顺序", names == ["f_1.png", "f_2.png", "f_3.png", "f_10.png"], str(names))

with create_frame_source(str(folder), stride=2) as src:
    idx = [f.info.frame_index for f in src]
check("文件夹：stride=2", idx == [0, 2], str(idx))

with create_frame_source(str(video)) as src:
    n = sum(1 for _ in src)
check("视频：逐帧读完", n == 20, f"{n} 帧")

with create_frame_source(str(video), stride=5) as src:
    idx = [f.info.frame_index for f in src]
check("视频：stride=5", idx == [0, 5, 10, 15], str(idx))

src = create_frame_source(str(video))
with src:
    src.seek(frame=12)
    first = next(iter(src)).info.frame_index  # next(iter(…))：只取一帧
check("视频：seek 到第 12 帧", first == 12, f"实际 {first}")
with src:  # 再次 with：从头开始
    again = next(iter(src)).info.frame_index
check("重新打开从头开始", again == 0)

check("纯数字字符串认成摄像头", type(create_frame_source("0")).__name__ == "CameraSource")
check("网络流地址认成视频源", isinstance(create_frame_source("rtsp://127.0.0.1:1/x"), VideoSource))

# ---------- 3. 错误输入 ----------
# lambda：把“要执行的那句代码”包成一个函数交给 raises，由它来调用并接住异常
msg = raises(lambda: create_frame_source(str(tmp / "nope" / "a.png")), ValueError)
check("不存在的图片：当场报错", "不存在" in msg, msg)
msg = raises(lambda: create_frame_source(str(tmp / "no_such_folder")), ValueError)
check("不存在的文件夹：说清楚“不存在”", "不存在" in msg, msg)
msg = raises(lambda: create_frame_source("hello"), ValueError)
check("认不出的输入：列出支持什么", "支持" in msg, msg[:40] + "…")
msg = raises(lambda: create_frame_source(str(tmp / "empty")).__enter__(), SourceOpenError)
check("空文件夹：说清楚“没有图片”", "没有图片" in msg, msg[:40] + "…")
msg = raises(lambda: create_frame_source(str(folder)).read(), SourceOpenError)
check("没打开就读：提示用 with", "with" in msg)

# ---------- 4. 后台线程包装器 ----------
with create_frame_source(str(folder), threaded=True) as src:
    names = [f.info.filename for f in src]
check("后台线程读文件夹：一帧不丢", len(names) == 4 and isinstance(src, ThreadedSource), str(names))


@dataclass(frozen=True)
class _BoomConfig(SourceConfig):
    pass


class _BoomSource(FrameSource):  # 第 2 帧时“驱动崩溃”
    def _open(self):
        self._i = 0

    def _read(self):
        self._i += 1
        if self._i == 2:
            raise OSError("模拟驱动崩溃")
        return Frame(
            image=np.zeros((1, 1, 3), np.uint8), info=FrameInfo(width=1, height=1, source_type="boom", source="boom")
        )

    def _close(self):
        pass

    def get_source_type(self):
        return "boom"


def _drain_boom():
    with ThreadedSource(_BoomSource(_BoomConfig()), read_timeout=3) as s:
        for _ in s:
            pass


msg = raises(_drain_boom, SourceReadError)
check("后台线程出错：异常带回主线程，不卡死", "模拟驱动崩溃" in msg, msg)

# ---------- 5. 独立性 ----------
offenders = []  # 违规的 import
for py in Path(__file__).parent.rglob("*.py"):  # frame_source 文件夹里的每个 .py
    tree = ast.parse(py.read_text(encoding="utf-8"))  # 把代码解析成语法树（不运行它）
    for node in ast.walk(tree):  # 遍历语法树的每个节点，找 import 语句
        mods = []
        if isinstance(node, ast.Import):
            mods = [a.name for a in node.names]
        # level == 0：绝对导入（from ladybug.xxx import …）；相对导入（from .core import …）不算
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            mods = [node.module]
        for m in mods:
            # 以 ladybug 开头、又不是 ladybug.frame_source 自己 → 依赖了宿主项目（自检脚本本身除外）
            if m.split(".")[0] == "ladybug" and not m.startswith("ladybug.frame_source") and py.name != "__main__.py":
                offenders.append(f"{py.name}: import {m}")
check("不依赖宿主项目（可整包拷走）", not offenders, "; ".join(offenders))

# ---------- 可选：摄像头 ----------
if "--camera" in sys.argv:
    try:
        with create_frame_source("0") as cam:
            f = next(iter(cam))
        check("摄像头：读到一帧", f.image is not None, f"{f.width}x{f.height}")
    except SourceOpenError as e:
        check("摄像头：读到一帧", False, str(e))

print(f"\n通过 {passed} 项，失败 {failed} 项")
sys.exit(1 if failed else 0)  # 退出码：0 = 全部通过；1 = 有失败（脚本、CI 能据此判断）

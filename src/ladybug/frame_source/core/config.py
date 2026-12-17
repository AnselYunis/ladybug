# 文件：src/ladybug/frame_source/core/config.py
# 作用：每种源一个配置类。配置类身兼两职：
#   1. 派发的钥匙：注册表看 type(配置) 决定造哪个源（下一步的 registry.py）；
#   2. 当场校验：路径存不存在、数值在不在范围内，构造配置时就检查，错了马上报。
#
# 用 dataclass(frozen=True)：
#   - 字段名写错，Python 构造时自己就报 TypeError（不需要第三方库）；
#   - frozen 不许改：源拿到配置以后，不会被别人悄悄改掉。

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .types import is_stream_url  # 同一个包里的模块用相对导入：整包拷到别的项目也能用

CAMERA_BACKENDS = ("auto", "msmf", "dshow", "v4l2")
CAMERA_CODECS = ("MJPG", "YUYV", "H264", "MP4V")


def _check_int(name: str, value: int, low: int, high: int) -> None:
    # bool 是 int 的子类（True == 1），这里把它排除掉，免得 fps=True 也能通过
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ValueError(f"{name} 应该是 {low}～{high} 之间的整数，收到 {value!r}")


@dataclass(frozen=True)
class SourceConfig:
    """所有配置的基类。identity：给人看的源标识，写日志用。"""

    @property
    def identity(self) -> str:
        return type(self).__name__


# 每个配置类都继承 SourceConfig，并且自己也写 @dataclass(frozen=True)：
# 字段写在类里面，dataclass 会自动生成 __init__，所以可以 CameraConfig(fps=60) 这样构造
@dataclass(frozen=True)
class CameraConfig(SourceConfig):
    """摄像头。width / height / fps 是“请求值”，实际生效多少由驱动决定。

    backend：auto（系统自选）/ msmf（Windows，高帧率）/ dshow（Windows，兼容好）/ v4l2（Linux）
    codec  ：编码。要高帧率必须 MJPG
    max_read_failures：连续读失败多少次才认为摄像头真的断了（偶尔丢一帧不算结束）
    """

    camera_id: int = 0  # 字段名: 类型 = 默认值
    width: int = 1280
    height: int = 720
    fps: int = 30
    backend: str = "auto"
    codec: str = "MJPG"
    max_read_failures: int = 10

    def __post_init__(self) -> None:  # dataclass 构造完自动调用：在这里校验
        _check_int("camera_id", self.camera_id, 0, 99)
        _check_int("width", self.width, 1, 7680)
        _check_int("height", self.height, 1, 4320)
        _check_int("fps", self.fps, 1, 1000)
        _check_int("max_read_failures", self.max_read_failures, 1, 1000)
        if self.backend not in CAMERA_BACKENDS:
            raise ValueError(f"backend 应该是 {CAMERA_BACKENDS} 之一，收到 {self.backend!r}")
        if self.codec not in CAMERA_CODECS:
            raise ValueError(f"codec 应该是 {CAMERA_CODECS} 之一，收到 {self.codec!r}")

    @property  # 覆盖基类的 identity：日志里显示成 "camera:0"
    def identity(self) -> str:
        return f"camera:{self.camera_id}"


@dataclass(frozen=True)
class VideoConfig(SourceConfig):
    """本地视频文件，或 rtsp / rtmp / http(s) 网络流。

    本地文件构造时检查存在；网络流没法事先检查，豁免。
    max_read_failures：只对网络流有效——网络抖动读失败时重试几次再放弃。
    """

    path: str  # 没有默认值的字段必须写在有默认值的前面
    max_read_failures: int = 30

    def __post_init__(self) -> None:
        _check_int("max_read_failures", self.max_read_failures, 1, 10000)
        # 不是网址、又不是存在的文件 → 当场报错（规矩 B）
        if not is_stream_url(self.path) and not Path(self.path).is_file():
            raise ValueError(f"视频文件不存在: {self.path}")

    @property
    def identity(self) -> str:
        return self.path


@dataclass(frozen=True)
class ImageConfig(SourceConfig):
    """单张本地图片（不支持网址）。"""

    path: str

    def __post_init__(self) -> None:
        if is_stream_url(self.path):
            raise ValueError(f"图片源不支持网址，请先下载到本地: {self.path}")
        if not Path(self.path).is_file():
            raise ValueError(f"图片文件不存在: {self.path}")

    @property
    def identity(self) -> str:
        return self.path


@dataclass(frozen=True)
class ImageListConfig(SourceConfig):
    """任意多张本地图片，按给定顺序逐张产出（图形界面里多选文件、跨文件夹挑图时用）。

    paths 传 list 也可以，构造时转成 tuple（frozen 配置里不能放可变的 list）。
    没有字符串写法：一个字符串表达不了“多张图”，请直接构造配置对象。
    """

    paths: tuple[str, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "paths", tuple(str(p) for p in self.paths))  # frozen 下只能这样改
        if not self.paths:
            raise ValueError("ImageListConfig.paths 不能为空")
        missing = [p for p in self.paths if not Path(p).is_file()]
        if missing:
            more = f" 等 {len(missing)} 个" if len(missing) > 3 else ""
            raise ValueError(f"图片文件不存在: {missing[:3]}{more}")

    @property
    def identity(self) -> str:
        return f"image_list:{len(self.paths)}张"


@dataclass(frozen=True)
class ImageFolderConfig(SourceConfig):
    """图片文件夹。

    recursive=True（默认）连子文件夹一起读：本组数据是 <物种>/<类型>/*.jpg 的两层结构，
    指到物种目录就该把两层都读进来；只有“这一层正好全是图”时才需要设成 False。
    """

    path: str
    recursive: bool = True

    def __post_init__(self) -> None:
        if not Path(self.path).is_dir():
            raise ValueError(f"文件夹不存在: {self.path}")

    @property
    def identity(self) -> str:
        return self.path


if __name__ == "__main__":
    # 自检：uv run python -m ladybug.frame_source.core.config
    print(CameraConfig(fps=60, backend="msmf"))
    print("identity:", CameraConfig(camera_id=1).identity)
    for bad in (
        lambda: CameraConfig(fps=0),
        lambda: CameraConfig(backend="usb"),
        lambda: CameraConfig(fsp=60),  # 字段名写错
        lambda: ImageConfig(path="no_such.bmp"),
    ):
        try:
            bad()
        except (ValueError, TypeError) as e:
            print(f"当场报错 {type(e).__name__}: {e}")
    cfg = CameraConfig()
    try:
        cfg.fps = 120  # frozen：不许改
    except Exception as e:
        print("配置不能改:", type(e).__name__)

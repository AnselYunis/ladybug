# 文件：src/ladybug/frame_source/sources/__init__.py
# 作用：import 这个子包 = import 各个源 = 各个 @register_source 执行 = 源登记进注册表。
#       （这个文件要等 image、video、camera 三个文件都写完再填。）

from .camera import CameraSource
from .image import ImageFolderSource, ImageSource
from .image_list import ImageListSource
from .video import VideoSource

__all__ = ["CameraSource", "ImageSource", "ImageFolderSource", "ImageListSource", "VideoSource"]

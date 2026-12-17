# 文件：src/ladybug/frame_source/wrappers/__init__.py
# 作用：“包装器”子包：套在任意一个源外面、给它增加能力的东西。包装器本身不是一种源，不进注册表。
#       （这个文件等 threaded.py 写完再填。）

from .threaded import SourceReadError, ThreadedSource

__all__ = ["ThreadedSource", "SourceReadError"]

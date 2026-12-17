# 文件：src/ladybug/frame_source/core/registry.py
# 作用：源注册表——“配置类型 → 源类”的一本花名册。本模块可扩展性的核心。
#
# 两条路，最后汇成一条：
#   build_from_config(配置)   主路：看 type(配置) 查表，造出对应的源。确定、不会猜错。
#   build_from_string("0")    便捷路：先按各源登记的“字符串规则”把字符串翻译成配置，再走主路。
#
# 为什么主路用“配置类型”而不用字符串？
#   "0" 可能是普通摄像头，也可能是深度相机、红外相机——字符串里根本没有这个信息。
#   而 CameraConfig(...) 和将来的 DepthConfig(...) 是两个不同的类型，一查就准。
#   所以：能“自证身份”的输入（文件路径、网址、纯数字的默认摄像头）才给字符串规则，
#         硬件类的源只认配置。
#
# 加一种源：在它自己的文件里写 @register_source(它的配置类, ...)，import 一下就接入。
#           本文件和 factory.py 一个字都不用改。

from __future__ import annotations

import logging
import os
from collections.abc import Callable
from pathlib import Path
from typing import NamedTuple

from .base import FrameSource
from .config import SourceConfig

logger = logging.getLogger(__name__)


class StrRule(NamedTuple):
    """一条字符串规则：某个源说“这样的字符串归我，翻译成这样的配置”。"""

    name: str  # 源类名，报错时用
    matcher: Callable[[str], bool]  # 判断：这个字符串归我吗？（不许抛异常）
    to_config: Callable[[str], SourceConfig]  # 翻译：字符串 → 配置


_BY_CONFIG: dict[type, type] = {}  # 配置类 → 源类（主表）
_STR_RULES: list[StrRule] = []  # 字符串规则（便捷路）


def register_source(
    config_cls: type,
    *,
    str_matcher: Callable[[str], bool] | None = None,
    str_to_config: Callable[[str], SourceConfig] | None = None,
):
    """装饰器：把一个源类登记到注册表。

        @register_source(VideoConfig,
                         str_matcher=lambda s: s.endswith(".mp4"),
                         str_to_config=lambda s: VideoConfig(path=s))
        class VideoSource(FrameSource): ...

    硬件类的源只给 config_cls，不给字符串规则。
    """
    if not (isinstance(config_cls, type) and issubclass(config_cls, SourceConfig)):
        raise TypeError(f"config_cls 必须是 SourceConfig 的子类，收到 {config_cls!r}")
    if (str_matcher is None) != (str_to_config is None):
        raise ValueError("str_matcher 和 str_to_config 要么都给，要么都不给")

    # 装饰器的“两层”：register_source(…) 先收下配置类和规则，返回 decorator；
    # Python 再把被装饰的类交给 decorator(类)——登记就发生在这里
    def decorator(source_cls: type) -> type:
        if not (isinstance(source_cls, type) and issubclass(source_cls, FrameSource)):
            raise TypeError(f"被注册的必须是 FrameSource 的子类，收到 {source_cls!r}")
        existing = _BY_CONFIG.get(config_cls)
        if existing is not None:
            if existing.__qualname__ != source_cls.__qualname__:
                raise ValueError(
                    f"配置 {config_cls.__name__} 已经属于 {existing.__name__}，"
                    f"不能再给 {source_cls.__name__}（一种配置只能对应一个源）"
                )
            # 同名的类再登记一次：同一个类被装饰两次、文件被 reload、或者直接运行了源文件做自检。
            # 用新的替换旧的，并删掉旧的字符串规则——否则会多出一条一模一样的规则，以后报“歧义”。
            _STR_RULES[:] = [r for r in _STR_RULES if r.name != existing.__name__]
        _BY_CONFIG[config_cls] = source_cls  # 主表：配置类 → 源类
        if str_matcher is not None:  # 给了字符串规则就再登记一条
            _STR_RULES.append(StrRule(source_cls.__name__, str_matcher, str_to_config))
        logger.debug(f"已注册源: {config_cls.__name__} → {source_cls.__name__}")
        return source_cls  # 原样返回：被装饰的类照常可用

    return decorator


def build_from_config(config: SourceConfig) -> FrameSource:
    """主路：按配置的类型造源（还没打开）。"""
    if not isinstance(config, SourceConfig):
        raise TypeError(f"需要一个 SourceConfig，收到 {type(config).__name__}")
    source_cls = _BY_CONFIG.get(type(config))  # 精确匹配类型：子类配置要自己注册，避免“猜”
    if source_cls is None:
        raise ValueError(f"没有源认领配置 {type(config).__name__}。已注册: {list_sources()}")
    return source_cls(config)


def _looks_like_path(text: str) -> bool:
    """看起来像路径吗：有扩展名，或者带路径分隔符。用来给出更准确的报错。"""
    return bool(Path(text).suffix) or os.sep in text or "/" in text


def build_from_string(text: str) -> FrameSource:
    """便捷路：字符串 → 配置 → 源。"""
    if not isinstance(text, str):
        raise TypeError(f"需要字符串，收到 {type(text).__name__}")
    hits = [rule for rule in _STR_RULES if rule.matcher(text)]  # 挨个问：这个字符串归你吗？
    if not hits:
        if _looks_like_path(text) and not Path(text).exists():
            raise ValueError(f"文件或文件夹不存在: {text}")
        raise ValueError(
            f"认不出这是什么输入: {text!r}。支持：摄像头编号（如 0）、视频文件或网络流、图片文件、图片文件夹"
        )
    if len(hits) > 1:
        raise ValueError(f"{text!r} 同时符合多个源的规则 {[h.name for h in hits]}，请改用配置对象明确指定")
    rule = hits[0]
    try:
        config = rule.to_config(text)  # 例如路径不存在，配置会在这里报错
    except (ValueError, TypeError) as e:
        raise ValueError(str(e)) from e
    return build_from_config(config)


def list_sources() -> dict[str, str]:
    """现在支持哪些源：{配置类名: 源类名}。"""
    # 字典推导式：把 {配置类: 源类} 变成 {"配置类名": "源类名"}，打印出来好读
    return {cfg.__name__: src.__name__ for cfg, src in _BY_CONFIG.items()}


if __name__ == "__main__":
    # 自检：uv run python -m ladybug.frame_source.core.registry
    # 现在还没有任何真正的源，自己造一个最小的来试注册表。
    from dataclasses import dataclass

    @dataclass(frozen=True)
    class DemoConfig(SourceConfig):
        name: str = "demo"

    demo_rule = register_source(
        DemoConfig, str_matcher=lambda s: s.startswith("demo:"), str_to_config=lambda s: DemoConfig(name=s[5:])
    )

    @demo_rule
    class DemoSource(FrameSource):
        def _open(self):
            pass

        def _read(self):
            return None

        def _close(self):
            pass

        def get_source_type(self):
            return "demo"

    print("已注册     :", list_sources())
    print("按配置     :", build_from_config(DemoConfig(name="a")))
    print("按字符串   :", build_from_string("demo:b"))
    demo_rule(DemoSource)  # 同一个类再登记一次：无害
    print("重复登记后 :", len(_STR_RULES), "条字符串规则（仍是 1 条，不会出现“歧义”）")
    for bad in ("xyz", "no_such_dir/a.bmp"):
        try:
            build_from_string(bad)
        except ValueError as e:
            print("报错       :", e)

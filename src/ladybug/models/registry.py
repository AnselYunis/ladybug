# 文件：src/ladybug/models/registry.py
# 作用：模型注册表的“代码一侧” —— 名字 → 建模函数。只回答“这个名字的模型怎么造”。
#
#   @register_model("resnet18")
#   def build_resnet18(num_classes: int = 6, pretrained: bool = True, freeze: bool = False):
#       """一句话说明"""
#       return ...
#
# 和之前的区别：in_channels / input_size / norm / lr / batch_size 不再写在装饰器里，
# 统一写在 configs/models.yaml（见 catalog.py）。原因：
#   1. 元数据只有一个来源，不会出现“代码里一个值、配置里另一个值”；
#   2. 改推荐超参、停用某个模型，只改配置，不改代码。
# 清单写错了（比如通道数和代码对不上）怎么办？uv run python -m ladybug.models verify 会按清单
# 真的造一遍、喂一次假数据，对不上当场报出来。
#
# 本文件不 import torch，导入很快。

import inspect
import sys
from collections.abc import Callable
from typing import Any

from ladybug.common.registry import Registry

__all__ = ["BUILDERS", "register_model", "declared_in"]

BUILDERS: Registry[Callable[..., Any]] = Registry("模型")

# 模型名 → 哪个模块调用了 register_model 登记它。catalog.py 用它核对 models.yaml 里的 module 写得对不对。
_DECLARED_IN: dict[str, str] = {}


def register_model(name: str) -> Callable[[Callable], Callable]:
    """装饰器：把一个建模函数登记到 BUILDERS。建模函数的第一个参数必须叫 num_classes。

    也可以不当装饰器用（同一个文件里循环登记一个家族时）：
        register_model("vgg16")(make_builder("vgg16", ...))
    """
    # 调用 register_model 的那个模块（就是模型文件本身）。用调用者而不是 builder.__module__：
    # 用工厂函数造出来的 builder，__module__ 是工厂所在的文件，不是登记它的文件。
    caller = sys._getframe(1).f_globals.get("__name__", "?")

    def decorator(builder: Callable) -> Callable:
        params = list(inspect.signature(builder).parameters)
        if not params or params[0] != "num_classes":
            raise ValueError(f"建模函数 {builder.__qualname__}（模型 {name}）的第一个参数必须叫 num_classes")
        BUILDERS.add(name, builder, origin=f"{caller}:{builder.__qualname__}")
        _DECLARED_IN[name] = caller
        return builder  # 原样返回：被装饰的函数在自己文件里照常能用

    return decorator


def declared_in(name: str) -> str | None:
    """模型 name 是在哪个模块里登记的；还没登记（所在文件还没被 import）时返回 None。"""
    return _DECLARED_IN.get(name)

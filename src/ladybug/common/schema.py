# 文件：src/ladybug/common/schema.py
# 作用：校验 YAML 读出来的配置。“配置应该长什么样”只写一次 —— 写在 dataclass 或函数签名的类型标注里。
#
# 一、配置节 → dataclass：parse(类, 原始dict, where)
#
#     @dataclass(frozen=True)
#     class Spec:
#         lr: float                        # 必填；写 1 也行，会转成 1.0
#         norm: Literal["dataset", "imagenet"]
#         tags: tuple[str, ...] = ()       # 选填；YAML 里写列表，转成元组
#         def __post_init__(self):         # 取值范围之类的规则写这里，raise ValueError("…") 即可
#             if self.lr <= 0: raise ValueError("lr 必须 > 0")
#
#     spec = parse(Spec, raw, where="configs/models.yaml › families.vgg")
#
# 二、YAML 里的参数 → 函数的关键字参数：bind_params(函数, 参数dict, where)
#     函数签名就是 schema：模型建模函数、数据检查项、扫描方式、划分方法的参数都这样校验。
#
# 两者检查的东西一样：不认识的键（会猜“是不是想写 xxx”）、缺少的必填项、类型、取值规则。
# 出错统一抛 ConfigError，消息以 where 开头 —— 看一眼就知道去哪个文件的哪一段改。
#
# 支持的类型标注：Any bool int float str Path、Literal[...]、X | None、list[X]、tuple[X, ...]、
# dict[str, X]、嵌套的 dataclass，以及它们的组合。够配置用了；更复杂的需求再考虑 pydantic。

import dataclasses
import difflib
import inspect
import types
import typing
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path
from typing import Any, Literal, TypeVar, Union, get_args, get_origin

__all__ = ["ConfigError", "parse", "check_keys", "convert", "bind_params", "param_specs", "join", "without_extensions"]

T = TypeVar("T")

_TYPE_NAMES = {bool: "布尔", int: "整数", float: "小数", str: "字符串", list: "列表", dict: "映射", type(None): "空值"}


class ConfigError(ValueError):
    """配置写错了。消息格式：“哪个文件 › 哪个字段: 哪里不对”。"""


def join(where: str, key: object) -> str:
    """拼出字段的位置：join("models.yaml › vgg", "lr") → "models.yaml › vgg.lr"。"""
    return f"{where}.{key}" if where else str(key)


def _describe(value: Any) -> str:
    text = repr(value)
    if len(text) > 60:
        text = text[:57] + "..."
    return f"{_TYPE_NAMES.get(type(value), type(value).__name__)} {text}"


def _type_name(tp: Any) -> str:
    return tp.__name__ if isinstance(tp, type) else str(tp).replace("typing.", "")


def without_extensions(raw: Mapping) -> dict:
    """去掉 x- 开头的顶层键。约定：这些键留给 YAML 锚点存放公共片段（同 docker compose），校验时忽略。

    x-common-checks: &common_checks
      image_readable: {}
      duplicate_content: {}
    datasets:
      a: {checks: {before_split: *common_checks}}
    """
    return {k: v for k, v in raw.items() if not (isinstance(k, str) and k.startswith("x-"))}


def check_keys(raw: Mapping, allowed: Iterable[str], where: str, *, noun: str = "键") -> None:
    """raw 里不能有 allowed 以外的键。拼错的键给出最像的候选。"""
    allowed = list(allowed)
    unknown = [k for k in raw if k not in allowed]
    if not unknown:
        return
    lines = []
    for key in unknown:
        guess = difflib.get_close_matches(str(key), allowed, n=1, cutoff=0.6)
        lines.append(f"不认识的{noun} {key!r}" + (f"，是不是想写 {guess[0]!r}？" if guess else ""))
    raise ConfigError(f"{where}: " + "；".join(lines) + f"（可用的{noun}：{', '.join(allowed) or '无'}）")


def parse(cls: type[T], raw: Any, where: str) -> T:
    """按 dataclass 的字段定义校验 raw（一个 dict），通过后构造出实例。"""
    if not isinstance(raw, Mapping):
        raise ConfigError(f"{where}: 应为“键: 值”映射，收到 {_describe(raw)}")
    fields = {f.name: f for f in dataclasses.fields(cls) if f.init}
    hints = typing.get_type_hints(cls)
    check_keys(raw, fields, where)
    missing = [
        name
        for name, f in fields.items()
        if f.default is dataclasses.MISSING and f.default_factory is dataclasses.MISSING and name not in raw
    ]
    if missing:
        raise ConfigError(f"{where}: 缺少必填项 {', '.join(missing)}")
    values = {key: convert(value, hints[key], join(where, key)) for key, value in raw.items()}
    try:
        return cls(**values)
    except ValueError as e:  # __post_init__ 里的取值规则
        raise ConfigError(f"{where}: {e}") from None


def convert(value: Any, tp: Any, where: str) -> Any:
    """检查 value 是否符合类型 tp，必要时做无损转换（int→float、list→tuple、str→Path）。"""
    if tp is Any:
        return value
    origin, args = get_origin(tp), get_args(tp)

    if origin in (Union, types.UnionType):  # X | Y | None
        if value is None and type(None) in args:
            return None
        candidates = [a for a in args if a is not type(None)]
        if len(candidates) == 1:
            return convert(value, candidates[0], where)
        for candidate in candidates:
            try:
                return convert(value, candidate, where)
            except ConfigError:
                continue
        raise ConfigError(f"{where}: 应为 {_type_name(tp)}，收到 {_describe(value)}")

    if origin is Literal:
        # 类型也要一致：True == 1、1.0 == 1 在 Python 里成立，但写进配置就是写错了
        if any(value == a and type(value) is type(a) for a in args):
            return value
        raise ConfigError(f"{where}: 只能是 {list(args)} 之一，收到 {_describe(value)}")

    if dataclasses.is_dataclass(tp):
        return parse(tp, value, where)

    if origin in (list, tuple) or tp in (list, tuple):
        if not isinstance(value, (list, tuple)):
            raise ConfigError(f"{where}: 应为列表，收到 {_describe(value)}")
        if (origin or tp) is tuple and args and args[-1] is not Ellipsis:  # 定长元组 tuple[int, int]
            if len(value) != len(args):
                raise ConfigError(f"{where}: 应有 {len(args)} 个元素，收到 {len(value)} 个")
            return tuple(convert(v, a, f"{where}[{i}]") for i, (v, a) in enumerate(zip(value, args, strict=False)))
        item_tp = args[0] if args else Any
        items = [convert(v, item_tp, f"{where}[{i}]") for i, v in enumerate(value)]
        return tuple(items) if (origin or tp) is tuple else items

    if origin is dict or tp is dict:
        if not isinstance(value, Mapping):
            raise ConfigError(f"{where}: 应为“键: 值”映射，收到 {_describe(value)}")
        key_tp, val_tp = args or (Any, Any)
        return {convert(k, key_tp, where): convert(v, val_tp, join(where, k)) for k, v in value.items()}

    if tp is bool and isinstance(value, bool):
        return value
    if tp is int and isinstance(value, int) and not isinstance(value, bool):
        return value
    if tp is float and isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    if tp is str and isinstance(value, str):
        return value
    if tp is Path and isinstance(value, (str, Path)):
        return Path(value)

    hint = ""
    if tp in (int, float) and isinstance(value, str):
        hint = "（数字不要加引号）"
    elif tp is str and isinstance(value, (bool, int, float)):
        hint = '（想写成文字的话加引号，比如 "01"）'
    raise ConfigError(f"{where}: 应为 {_type_name(tp)}，收到 {_describe(value)}{hint}")


# ---------------------------------------------------------------- 函数参数


def _hints(func: Callable) -> dict[str, Any]:
    try:
        return typing.get_type_hints(func)
    except Exception:  # 标注里引用了运行时拿不到的名字：退化为不检查类型
        return {}


def _configurable(func: Callable, skip: int) -> list[inspect.Parameter]:
    """函数里归配置管的参数：跳过前 skip 个（由程序传入），也不含 *args / **kwargs。"""
    params = list(inspect.signature(func).parameters.values())[skip:]
    kinds = (inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.KEYWORD_ONLY)
    return [p for p in params if p.kind in kinds]


def bind_params(func: Callable, params: Mapping[str, Any] | None, where: str, *, skip: int = 1) -> dict[str, Any]:
    """把配置里写的参数对到函数签名上，返回校验 + 转换后的关键字参数。

    skip：跳过前几个参数，它们由程序传入、不归配置管（比如检查项的第一个参数 snapshot）。
    """
    params = dict(params or {})
    accepted = {p.name: p for p in _configurable(func, skip)}
    check_keys(params, accepted, where, noun="参数")
    missing = [name for name, p in accepted.items() if p.default is p.empty and name not in params]
    if missing:
        raise ConfigError(f"{where}: 缺少必填参数 {', '.join(missing)}")
    hints = _hints(func)
    return {key: convert(value, hints.get(key, Any), join(where, key)) for key, value in params.items()}


def param_specs(func: Callable, *, skip: int = 1) -> list[str]:
    """函数可配置参数的说明，例：["width: int（必填）", "modes: tuple[str, ...] = ('L',)"]。"""
    hints = _hints(func)
    specs = []
    for p in _configurable(func, skip):
        text = p.name + (f": {_type_name(hints[p.name])}" if p.name in hints else "")
        text += "（必填）" if p.default is p.empty else f" = {p.default!r}"
        specs.append(text)
    return specs


if __name__ == "__main__":

    @dataclasses.dataclass(frozen=True)
    class Demo:
        lr: float
        norm: Literal["dataset", "imagenet"] = "dataset"
        sizes: tuple[int, ...] = ()

    print(parse(Demo, {"lr": 1, "sizes": [1, 2]}, "demo.yaml › x"))
    for bad in ({"lr": "1e-3"}, {"lrr": 0.1}, {"lr": 0.1, "norm": "image"}, {}):
        try:
            parse(Demo, bad, "demo.yaml › x")
        except ConfigError as err:
            print("✗", err)

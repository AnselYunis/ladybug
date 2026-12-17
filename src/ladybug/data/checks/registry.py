# -*- coding: utf-8 -*-
# 文件：src/ladybug/data/checks/registry.py
# 作用：检查项的注册表，以及“配置里写的一项检查”（CheckSpec）怎么校验。
#
#   @register_check("image_size")
#   def image_size(snap: Snapshot, width: int, height: int) -> Iterator[Finding]: ...
#
# 第一个参数是快照，由程序传入；其余参数来自 datasets.yaml 的 params，按类型标注校验。
# 需要 split 列的检查（只能在划分之后跑）注册时写 requires_split=True。

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field, replace
from typing import Any, Literal

from ladybug.common.registry import Registry
from ladybug.common.schema import ConfigError, bind_params, join
from ladybug.data.checks.findings import Finding

__all__ = ["CheckDef", "CHECKS", "register_check", "CheckSpec", "compile_plan"]


@dataclass(frozen=True)
class CheckDef:
    name: str
    func: Callable[..., Iterable[Finding]]
    requires_split: bool

    @property
    def description(self) -> str:
        return ((self.func.__doc__ or "").strip().splitlines() or [""])[0]


CHECKS: Registry[CheckDef] = Registry("数据检查项")


def register_check(name: str, *, requires_split: bool = False) -> Callable[[Callable], Callable]:
    def decorator(func: Callable) -> Callable:
        CHECKS.add(name, CheckDef(name, func, requires_split), origin=f"{func.__module__}:{func.__qualname__}")
        return func
    return decorator


@dataclass(frozen=True)
class CheckSpec:
    """datasets.yaml 里的一项检查（名字是外层的键）。"""
    params: dict[str, Any] = field(default_factory=dict)
    enabled: bool = True
    severity: Literal["info", "warning", "error"] | None = None   # 统一改写这一项发现的级别（提示不变）
    # 没有“剔除”选项：检查只报告。要不要剔除，由人看过报告后写进数据集配置的 exclude 清单（M9、M10）


def compile_plan(raw: Mapping[str, CheckSpec], where: str, *, after_split: bool) -> dict[str, CheckSpec]:
    """读配置时一次查完：检查项存在吗、阶段对吗、参数和函数签名对得上吗。"""
    plan = {}
    for name, spec in raw.items():
        item = join(where, name)
        if name not in CHECKS:
            raise ConfigError(f"{item}: {CHECKS.missing_message(name)}")
        check = CHECKS.get(name)
        if check.requires_split and not after_split:
            raise ConfigError(f"{item}: 这一项要用到 split 列，只能写在 after_split 里")
        params = bind_params(check.func, spec.params, join(item, "params"), skip=1)
        plan[name] = replace(spec, params=params)
    return plan

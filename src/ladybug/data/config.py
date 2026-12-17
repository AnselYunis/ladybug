# -*- coding: utf-8 -*-
# 文件：src/ladybug/data/config.py
# 作用：读 configs/datasets.yaml → 每个数据集一个 DatasetConfig。
#       读的时候就把能查的都查完：字段和类型、类别表、layout / split / checks 的名字是否已注册、
#       参数和函数签名是否对得上。写错了一开始就报，而不是扫描几分钟之后。

import importlib
import re
from pathlib import Path
from typing import Any

from ladybug.common.paths import CONFIG_DIR, rel, resolve_path
from ladybug.common.registry import Registry
from ladybug.common.schema import ConfigError, bind_params, check_keys, convert, join, parse, without_extensions
from ladybug.data.checks import CheckSpec, compile_plan
from ladybug.data.config_model import DatasetConfig, DatasetEntry, MethodSpec, read_config_file
from ladybug.data.layouts import LAYOUTS
from ladybug.data.splitters import SPLITTERS, check_params

__all__ = ["DEFAULT_PATH", "load_datasets", "get_dataset"]

DEFAULT_PATH = CONFIG_DIR / "datasets.yaml"
_NAME = re.compile(r"[a-z0-9][a-z0-9_-]*")          # 数据集名允许中划线，如 ladybug


def _classes(value: Any, where: str) -> tuple[tuple[str, ...], dict[str, str]]:
    """[Cr, In, …] 或 {Cr: 龟裂, …}。顺序 = 标签编号。"""
    if isinstance(value, list):
        names = [convert(v, str, f"{where}[{i}]") for i, v in enumerate(value)]
        shown = dict(zip(names, names))
    elif isinstance(value, dict):
        names = [convert(k, str, f"{where} 的键") for k in value]
        shown = {n: n if v is None else convert(v, str, join(where, n)) for n, v in zip(names, value.values())}
    else:
        raise ConfigError(f"{where}: 应为列表 [a, b] 或“类别: 显示名”映射")
    if not names:
        raise ConfigError(f"{where}: 至少要有一个类别")
    if repeated := sorted({n for n in names if names.count(n) > 1}):
        raise ConfigError(f"{where}: 类别重复：{repeated}")
    return tuple(names), shown


def _method(registry: Registry, spec: MethodSpec, where: str) -> MethodSpec:
    """method 必须已注册；params 按函数签名校验（第一个参数由程序传入）。"""
    if spec.method not in registry:
        raise ConfigError(f"{join(where, 'method')}: {registry.missing_message(spec.method)}")
    return MethodSpec(spec.method, bind_params(registry.get(spec.method), spec.params, join(where, "params")))


def _split(spec: MethodSpec, where: str) -> MethodSpec:
    """划分方法除了签名，还要过它注册时提供的取值规则（比如比例之和为 1）。"""
    compiled = _method(SPLITTERS, spec, where)
    try:
        check_params(compiled.method, compiled.params)
    except ValueError as e:
        raise ConfigError(f"{join(where, 'params')}: {e}") from None
    return compiled


def _build(name: str, raw: Any, where: str, source: Path) -> DatasetConfig:
    if not _NAME.fullmatch(str(name)):
        raise ConfigError(f"{where}: 数据集名不合法（小写字母或数字开头，只含小写字母、数字、_、-）")
    entry = parse(DatasetEntry, raw, where)
    classes, shown = _classes(entry.classes, join(where, "classes"))
    checks = join(where, "checks")
    return DatasetConfig(
        name=name, description=entry.description, root=resolve_path(entry.root), classes=classes,
        display_names=shown, channels=entry.channels, exclude=entry.exclude, source=source,
        layout=_method(LAYOUTS, entry.layout, join(where, "layout")),
        split=_split(entry.split, join(where, "split")),
        checks_before_split=compile_plan({k: v or CheckSpec() for k, v in entry.checks.before_split.items()},
                                        join(checks, "before_split"), after_split=False),
        checks_after_split=compile_plan({k: v or CheckSpec() for k, v in entry.checks.after_split.items()},
                                        join(checks, "after_split"), after_split=True))


def load_datasets(path: str | Path = DEFAULT_PATH) -> dict[str, DatasetConfig]:
    """读并校验整份 datasets.yaml。一个数据集写错，整份都不通过 —— 早发现。"""
    path, where = Path(path), rel(Path(path))
    raw = without_extensions(read_config_file(path))
    check_keys(raw, ("version", "plugins", "datasets"), where)
    if raw.get("version") != 1:
        raise ConfigError(f"{where}: version 应为 1，收到 {raw.get('version')!r}")
    for i, module in enumerate(convert(raw.get("plugins") or [], list[str], join(where, "plugins"))):
        try:
            importlib.import_module(module)            # 插件导入时会用 @register_check 等登记自己
        except Exception as e:
            raise ConfigError(f"{where} › plugins[{i}]: 导入 {module} 失败（{type(e).__name__}: {e}）") from e
    datasets = raw.get("datasets") or {}
    if not isinstance(datasets, dict):
        raise ConfigError(f"{where} › datasets: 应为“数据集名: …”映射")
    return {name: _build(name, entry, f"{where} › datasets.{name}", path) for name, entry in datasets.items()}


def get_dataset(name: str, path: str | Path = DEFAULT_PATH) -> DatasetConfig:
    datasets = load_datasets(path)
    check_keys({name: None}, datasets, rel(Path(path)), noun="数据集")    # 写错了会提示“是不是想写 …”
    return datasets[name]

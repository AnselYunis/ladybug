# -*- coding: utf-8 -*-
# 文件：src/ladybug/data/config_model.py
# 作用：数据集配置“长什么样”。两层 dataclass：
#   DatasetEntry   YAML 里一个数据集的形状，只用来校验（M2 的 parse 按它的字段和类型标注查）
#   DatasetConfig  校验、解析之后的结果。流水线的每一步只从它取信息
#
# exclude 是“人的决定”：看过检查报告后，确认要剔除的样本逐条写上原因。
# 程序只照着执行、记进 dropped.csv，自己从不删数据。

import hashlib
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Literal

from ladybug.common.schema import ConfigError
from ladybug.common.yaml_io import YamlError, load_yaml
from ladybug.data.checks import CheckSpec

__all__ = ["MethodSpec", "ChecksEntry", "DatasetEntry", "DatasetConfig"]


@dataclass(frozen=True)
class MethodSpec:
    """“用哪个已注册的方法 + 它的参数”。layout 和 split 都是这个形状。"""
    method: str
    params: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ChecksEntry:
    before_split: dict[str, CheckSpec | None] = field(default_factory=dict)   # {} 和 null 都表示“默认设置”
    after_split: dict[str, CheckSpec | None] = field(default_factory=dict)


@dataclass(frozen=True)
class DatasetEntry:
    root: str
    classes: Any                     # 列表或“类别: 显示名”映射，单独校验，报错更具体
    layout: MethodSpec
    split: MethodSpec
    channels: Literal[1, 3] = 1
    description: str = ""
    checks: ChecksEntry = field(default_factory=ChecksEntry)
    exclude: dict[str, str] = field(default_factory=dict)      # 路径 → 剔除原因

    def __post_init__(self) -> None:          # 取值规则：M2 的 parse 会把这里的 ValueError 变成 ConfigError
        for path, reason in self.exclude.items():
            if "\\" in path or path.startswith(("/", "./")):
                raise ValueError(f"exclude 的路径 {path!r} 应相对 root、用正斜杠，如 Pa_105.bmp 或 cat/001.png")
            if not reason.strip() or reason.strip().upper().startswith("TODO"):
                raise ValueError(f"exclude 里 {path} 的原因还没写：审核后写明为什么剔除")


@dataclass(frozen=True)
class DatasetConfig:
    name: str
    description: str
    root: Path                       # 绝对路径
    classes: tuple[str, ...]         # 顺序 = 标签编号
    display_names: dict[str, str]    # 类别 → 写日志、报告用的名字
    channels: int
    layout: MethodSpec
    split: MethodSpec
    checks_before_split: dict[str, CheckSpec]
    checks_after_split: dict[str, CheckSpec]
    exclude: dict[str, str]          # 审核后决定剔除的样本：路径 → 原因
    source: Path                     # 来自哪个配置文件

    def display(self, class_name: str) -> str:
        """日志里的类别名：Cr(龟裂)；没写显示名时就是 Cr。"""
        shown = self.display_names.get(class_name, class_name)
        return class_name if shown == class_name else f"{class_name}({shown})"

    @property
    def fingerprint(self) -> str:
        """决定“产物长什么样”的那部分配置的指纹（不含说明、不含 root 位置）。改了它，旧产物就过期了。"""
        payload = {"classes": self.classes, "channels": self.channels, "layout": asdict(self.layout),
                   "split": asdict(self.split), "exclude": self.exclude,
                   "checks": [{k: asdict(v) for k, v in stage.items()}
                              for stage in (self.checks_before_split, self.checks_after_split)]}
        text = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
        return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def read_config_file(path: Path) -> dict[str, Any]:
    """读人手写的配置文件。YAML 本身写错（键重复、缩进不对……）也是“配置写错”，统一抛 ConfigError。"""
    try:
        return load_yaml(path)
    except YamlError as e:
        raise ConfigError(str(e)) from e

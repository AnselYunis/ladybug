# -*- coding: utf-8 -*-
# 文件：src/ladybug/data/checks/findings.py
# 作用：一条“发现” = 级别 + 人能读懂的消息 + 涉及的样本。检查项只产出它，不做任何处理：
#       要不要剔除那些样本，由人看过报告后决定（写进数据集配置的 exclude 清单）。

from collections.abc import Iterable
from dataclasses import dataclass
from enum import IntEnum

__all__ = ["Severity", "Finding", "info", "warning", "error", "preview"]


class Severity(IntEnum):
    INFO = 0        # 提示：给人看的统计，不算问题
    WARNING = 1     # 警告：记下来，不挡路
    ERROR = 2       # 错误：挡住后续步骤，直到人处理（修数据、改配置，或者审核后写进 exclude）

    @property
    def label(self) -> str:
        return ("提示", "警告", "错误")[self]


@dataclass(frozen=True)
class Finding:
    severity: Severity
    message: str
    paths: tuple[str, ...] = ()       # 涉及的样本（相对 root 的路径）：审核时看的就是它们


def info(message: str, paths: Iterable[str] = ()) -> Finding:
    return Finding(Severity.INFO, message, tuple(paths))


def warning(message: str, paths: Iterable[str] = ()) -> Finding:
    return Finding(Severity.WARNING, message, tuple(paths))


def error(message: str, paths: Iterable[str] = ()) -> Finding:
    return Finding(Severity.ERROR, message, tuple(paths))


def preview(items: Iterable[object], n: int = 3) -> str:
    """消息里举例用：preview(["a", "b", "c", "d"]) → "a、b、c 等 4 个"。"""
    items = [str(x) for x in items]
    head = "、".join(items[:n])
    return head if len(items) <= n else f"{head} 等 {len(items)} 个"

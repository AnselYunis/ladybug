# -*- coding: utf-8 -*-
# 文件：src/ladybug/data/splitters.py
# 作用：划分方法。输入快照的表（副本），输出“每一行分到哪一份”（pd.Series，索引与输入一致）。
#       划分方法不碰快照，由流水线调用 derive.add_split 得到新快照，所以很容易单独测试。
#
#   @register_splitter("my_split", check_params=可选的参数检查)
#   def my_split(frame: pd.DataFrame, 参数: 类型 = 默认值) -> pd.Series: ...
#
# 参数两层校验，都在读配置时完成：类型看函数签名（M9 的 bind_params）；
# 取值之间的关系（比如各份比例之和为 1）类型标注表达不了，注册时用 check_params 提供。

from collections.abc import Callable

import pandas as pd
from sklearn.model_selection import train_test_split

from ladybug.common.registry import NAME_RULE, Registry
from ladybug.data.fingerprint import HASH_COLUMN
from ladybug.data.table import UNKNOWN

__all__ = ["SPLITTERS", "SplitRefused", "register_splitter", "check_params"]

SPLITTERS: Registry[Callable[..., pd.Series]] = Registry("划分方法")
_PARAM_CHECKS: dict[str, Callable[[dict], None]] = {}


class SplitRefused(ValueError):
    """输入不满足划分方法的前提。不是程序的 bug，是需要人处理的数据问题。"""


def register_splitter(name: str, *, check_params: Callable[[dict], None] | None = None):
    def decorator(func: Callable[..., pd.Series]) -> Callable[..., pd.Series]:
        SPLITTERS.add(name, func)
        if check_params is not None:
            _PARAM_CHECKS[name] = check_params
        return func
    return decorator


def check_params(method: str, params: dict) -> None:
    """执行 method 注册时提供的参数检查（没提供就什么都不做）。不满足时 raise ValueError。"""
    if method in _PARAM_CHECKS:
        _PARAM_CHECKS[method](params)


def _check_ratios(ratios: dict[str, float]) -> None:
    if len(ratios) < 2:
        raise ValueError(f"ratios 至少要有两份，收到 {ratios}")
    if bad := [n for n in ratios if not NAME_RULE.fullmatch(n)]:
        raise ValueError(f"划分名不合法：{bad}（小写字母开头，只含小写字母、数字、下划线）")
    if bad := [n for n, r in ratios.items() if r <= 0]:
        raise ValueError(f"比例必须 > 0：{bad}")
    if abs(sum(ratios.values()) - 1) > 1e-6:
        raise ValueError(f"ratios 加起来应为 1，现在是 {sum(ratios.values()):g}")


def _require_clean(frame: pd.DataFrame) -> None:
    """随机划分的前提：每行类别已知、没有内容相同的两行。不满足就拒绝，而不是“碰运气”。"""
    if (unknown := frame[frame["label"] == UNKNOWN]["path"].tolist()):
        raise SplitRefused(f"{len(unknown)} 张图的类别不在 classes 里（如 {unknown[:2]}）。"
                           f"审核后改 classes，或把它们写进数据集配置的 exclude")
    dup = frame[frame[HASH_COLUMN].duplicated(keep=False)].sort_values("path")["path"].tolist()
    if dup:
        raise SplitRefused(f"有内容完全相同的图（{dup[:4]}），随机划分可能把它们分进不同的份、造成泄漏。"
                           f"审核后把要剔除的副本写进数据集配置的 exclude")


@register_splitter("stratified", check_params=lambda p: _check_ratios(p["ratios"]))
def stratified(frame: pd.DataFrame, ratios: dict[str, float], seed: int = 42) -> pd.Series:
    """按类别分层随机划分：每一份里各类别的比例与整体一致。ratios 例：{train: 0.7, val: 0.15, test: 0.15}"""
    _check_ratios(ratios)
    _require_clean(frame)
    names = list(ratios)
    result = pd.Series(pd.Categorical([None] * len(frame), categories=names), index=frame.index)
    # 依次切：先从全部里切出第一份，再从剩下的里切第二份……最后剩下的就是最后一份。
    # 每一刀传“整数张数”给 sklearn，不传比例：比例之间做除法会带进浮点误差，可能差一张。
    remaining, share = frame, 1.0
    for name in names[:-1]:
        n_take = round(len(remaining) * ratios[name] / share)
        try:
            taken, remaining = train_test_split(remaining, train_size=n_take, stratify=remaining["label"],
                                                random_state=seed)
        except ValueError as e:
            raise ValueError(f"分层划分出 {name}（从 {len(remaining)} 张里取 {n_take} 张）失败：{e}。"
                            f"通常是某个类别太少，看看 class_balance 的结果") from e
        result[taken.index] = name
        share -= ratios[name]
    result[remaining.index] = names[-1]
    return result


@register_splitter("predefined")
def predefined(frame: pd.DataFrame, rename: dict[str, str] | None = None) -> pd.Series:
    """沿用数据自带的划分（扫描得到的 source_split 列），rename 可改名，如 {valid: val}"""
    if "source_split" not in frame.columns:
        raise ValueError("predefined 需要 source_split 列（layout 用 split_folders，或 csv_index 指定 split_column）")
    values = frame["source_split"].replace(rename or {})
    usual = ("train", "val", "test")
    order = [s for s in usual if s in set(values)] + sorted(set(values) - set(usual))
    return pd.Series(pd.Categorical(values, categories=order), index=frame.index)

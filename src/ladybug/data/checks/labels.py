# -*- coding: utf-8 -*-
# 文件：src/ladybug/data/checks/labels.py
# 作用：类别与内容层面的检查。不用解码图片，只看表和内容哈希，很快。

from collections.abc import Iterator

from ladybug.data.checks.findings import Finding, error, info, preview, warning
from ladybug.data.checks.registry import register_check
from ladybug.data.fingerprint import HASH_COLUMN
from ladybug.data.snapshot import Snapshot
from ladybug.data.table import UNKNOWN


@register_check("class_known")
def class_known(snap: Snapshot) -> Iterator[Finding]:
    """每张图的类别都在 classes 里（故意不要某些类别时，审核后把它们写进 exclude）"""
    frame = snap.frame
    unknown = frame[frame["label"] == UNKNOWN]
    if len(unknown):
        names = preview(sorted(unknown["class_name"].unique()), 5)
        yield error(f"{len(unknown)} 张图的类别（{names}）不在 classes 里：{preview(unknown['path'])}",
                    paths=unknown["path"])


@register_check("class_balance")
def class_balance(snap: Snapshot, max_ratio: float = 3.0, min_per_class: int = 1) -> Iterator[Finding]:
    """各类样本数：每类至少 min_per_class 张，且最多类 ÷ 最少类 不超过 max_ratio"""
    counts = snap.class_counts()
    yield info("各类数量：" + "  ".join(f"{c}={n}" for c, n in counts.items()))
    too_few = counts[counts < min_per_class]
    if len(too_few):
        yield error(f"{len(too_few)} 个类别不足 {min_per_class} 张：" + "、".join(f"{c}={n}" for c, n in too_few.items()))
    present = counts[counts > 0]
    if len(present) >= 2 and (ratio := present.max() / present.min()) > max_ratio:
        yield warning(f"类别不均衡：{present.idxmax()} 有 {present.max()} 张，{present.idxmin()} 有 {present.min()} 张，"
                      f"比例 {ratio:.3f} 超过 {max_ratio:g}")


@register_check("duplicate_content")
def duplicate_content(snap: Snapshot) -> Iterator[Finding]:
    """内容完全相同的图：同类 → 警告，指出多余的副本；跨类 → 错误，标签自相矛盾"""
    frame = snap.frame
    dup = frame[frame[HASH_COLUMN].duplicated(keep=False)].sort_values("path")
    copies, conflicts = {}, []
    for _, group in dup.groupby(HASH_COLUMN):
        if group["label"].nunique() == 1:
            first = group["path"].iloc[0]                        # 路径排第一的那张算“原图”
            copies.update({p: first for p in group["path"].iloc[1:]})
        else:
            conflicts += group["path"].tolist()                  # 不知道哪个标签对，全部列出
    if copies:
        pairs = [f"{copy} = {first}" for copy, first in copies.items()]
        yield warning(f"{len(copies)} 张图与同类的另一张内容完全相同：{preview(pairs)}", paths=list(copies))
    if conflicts:
        yield error(f"{len(conflicts)} 张图内容相同但类别不同（标签矛盾）：{preview(conflicts)}", paths=conflicts)

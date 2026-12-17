# -*- coding: utf-8 -*-
# 文件：src/ladybug/data/review.py
# 作用：从检查报告生成一段 exclude 草稿，交给人审核。
#
# 工具只给建议，不做决定：草稿里每条的原因都是 TODO，原样粘进配置会被拒绝（config_model 的规则）。
# 人看过样本：确认要剔除的，把 TODO 改成真正的原因；不该剔除的，删掉那一行，去修数据或改配置。

from collections.abc import Iterable, Mapping

from ladybug.data.checks import CheckReport, Severity

__all__ = ["exclusion_draft"]


def exclusion_draft(reports: Iterable[CheckReport], already: Mapping[str, str]) -> str:
    """报告指出的样本（警告及以上，且还不在 exclude 里）→ 可以粘进 datasets.yaml 的草稿。没有就返回空串。"""
    lines, seen = [], set(already)
    for report in reports:
        for result in report.results:
            for finding in result.findings:
                paths = [p for p in finding.paths if p not in seen]
                if finding.severity == Severity.INFO or not paths:
                    continue
                lines.append(f"      # {result.name}（{finding.severity.label}）{finding.message}")
                lines += [f"      {p}: TODO 审核后写明为什么剔除" for p in paths]
                seen.update(paths)
    if not lines:
        return ""
    return "\n".join(([] if already else ["    exclude:"]) + lines)

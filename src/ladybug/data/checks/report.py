# -*- coding: utf-8 -*-
# 文件：src/ladybug/data/checks/report.py
# 作用：检查的结果。一项检查 → CheckResult；同一个快照上的一组检查 → CheckReport。

from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from ladybug.common.perf import format_seconds
from ladybug.common.text import format_table
from ladybug.data.checks.findings import Finding, Severity

__all__ = ["Status", "CheckResult", "CheckReport", "DataCheckError"]


class Status(StrEnum):
    PASSED = "passed"
    WARNING = "warning"
    FAILED = "failed"
    CRASHED = "crashed"       # 检查代码自己抛了异常
    SKIPPED = "skipped"

    @property
    def label(self) -> str:
        return {"passed": "✓ 通过", "warning": "! 警告", "failed": "✗ 失败",
                "crashed": "✗ 出错", "skipped": "- 跳过"}[self.value]


@dataclass(frozen=True)
class CheckResult:
    name: str
    status: Status
    findings: tuple[Finding, ...]
    seconds: float
    note: str = ""

    @property
    def blocking(self) -> bool:
        return self.status in (Status.FAILED, Status.CRASHED)

    def to_dict(self, max_paths: int = 20) -> dict[str, Any]:
        found = [{"severity": f.severity.name.lower(), "message": f.message,
                  "paths_total": len(f.paths), "paths": list(f.paths[:max_paths])} for f in self.findings]
        return {"name": self.name, "status": self.status.value, "seconds": round(self.seconds, 3),
                **({"note": self.note} if self.note else {}), "findings": found}


@dataclass(frozen=True)
class CheckReport:
    stage: str
    snapshot: str             # 这组检查共同作用的那个快照的指纹
    rows: int
    results: tuple[CheckResult, ...]

    @property
    def ok(self) -> bool:
        return not any(r.blocking for r in self.results)

    def table(self) -> str:
        rows = [[r.name, r.status.label, format_seconds(r.seconds), r.note] for r in self.results]
        lines = [f"数据检查 [{self.stage}] · 快照 {self.snapshot}（{self.rows} 行）",
                 format_table(["检查项", "结果", "耗时", "备注"], rows, right=[2])]
        lines += [f"  [{f.severity.label}] {r.name}: {f.message}" for r in self.results for f in r.findings]
        n = {s: sum(r.status == s for r in self.results) for s in Status}
        lines.append(f"  结论：{'通过' if self.ok else '未通过'}（通过 {n[Status.PASSED]}，警告 {n[Status.WARNING]}，"
                     f"失败 {n[Status.FAILED] + n[Status.CRASHED]}，跳过 {n[Status.SKIPPED]}）")
        return "\n".join(lines)

    def to_dict(self) -> dict[str, Any]:
        return {"stage": self.stage, "snapshot": self.snapshot, "rows": self.rows, "ok": self.ok,
                "results": [r.to_dict() for r in self.results]}


class DataCheckError(RuntimeError):
    """检查没通过，流水线停在这里。消息里列出所有挡路的问题。"""

    def __init__(self, report: CheckReport) -> None:
        self.report = report
        lines = [f"数据检查未通过（{report.stage}，快照 {report.snapshot}）："]
        lines += [f"  {r.name}: {f.message}" for r in report.results if r.blocking
                  for f in r.findings if f.severity == Severity.ERROR]
        super().__init__("\n".join(lines))

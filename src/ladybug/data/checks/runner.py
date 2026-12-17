# -*- coding: utf-8 -*-
# 文件：src/ladybug/data/checks/runner.py
# 作用：聚合执行 —— 在同一个快照上依次跑完计划里的检查项，汇总成一份报告。
#
#   - 某一项失败、甚至检查代码自己出错，都不影响其余项：一次看到全部问题；
#   - 文件内容和快照对不上（SnapshotIntegrityError）时立即停止：数据已经不是同一份了；
#   - 每项结束后核对快照指纹，谁改了快照立刻报错。

import logging
import time
from collections.abc import Iterable, Mapping
from dataclasses import replace

from ladybug.data.checks.findings import Finding, Severity, error
from ladybug.data.checks.registry import CHECKS, CheckSpec
from ladybug.data.checks.report import CheckReport, CheckResult, Status
from ladybug.data.snapshot import Snapshot, SnapshotIntegrityError

__all__ = ["run_checks"]

logger = logging.getLogger(__name__)

_STATUS = {Severity.INFO: Status.PASSED, Severity.WARNING: Status.WARNING, Severity.ERROR: Status.FAILED}


def _status_of(findings: Iterable[Finding]) -> Status:
    return _STATUS[max((f.severity for f in findings), default=Severity.INFO)]


def _run_one(snap: Snapshot, name: str, spec: CheckSpec) -> CheckResult:
    if not spec.enabled:
        return CheckResult(name, Status.SKIPPED, (), 0.0, note="配置里停用")
    check = CHECKS.get(name)
    if check.requires_split and not snap.splits:
        return CheckResult(name, Status.SKIPPED, (), 0.0, note="需要先划分")

    start = time.perf_counter()
    try:
        findings = tuple(check.func(snap, **spec.params))
        if wrong := [f for f in findings if not isinstance(f, Finding)]:
            raise TypeError(f"检查项应当 yield Finding，却给出了 {type(wrong[0]).__name__}")
    except SnapshotIntegrityError:
        raise
    except Exception as e:
        logger.error(f"检查项 {name} 自身出错", exc_info=True)
        crash = error(f"检查项自身出错：{type(e).__name__}: {e}")
        return CheckResult(name, Status.CRASHED, (crash,), time.perf_counter() - start)
    seconds = time.perf_counter() - start

    if spec.severity:                                  # 配置统一改写级别（提示不变）
        level = Severity[spec.severity.upper()]
        findings = tuple(replace(f, severity=level) if f.severity > Severity.INFO else f for f in findings)
    return CheckResult(name, _status_of(findings), findings, seconds)


def run_checks(snap: Snapshot, plan: Mapping[str, CheckSpec], *, stage: str) -> CheckReport:
    results = []
    for name, spec in plan.items():
        results.append(_run_one(snap, name, spec))
        snap.verify_unchanged()
    return CheckReport(stage, snap.fingerprint, len(snap), tuple(results))

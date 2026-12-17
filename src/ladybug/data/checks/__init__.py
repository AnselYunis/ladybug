# -*- coding: utf-8 -*-
# 文件：src/ladybug/data/checks/__init__.py
# 作用：数据检查的对外接口。导入本包即注册九个内置检查项：
#   image.py       image_readable / image_size / image_mode
#   labels.py      class_known / class_balance / duplicate_content
#   split.py       split_class_coverage / split_leakage（划分之后）
#   resolution.py  min_short_side（本组新增）
# 项目外的检查项：在任意模块里 @register_check，再把模块名写进 datasets.yaml 的 plugins。

from ladybug.data.checks.findings import Finding, Severity, error, info, preview, warning
from ladybug.data.checks.registry import CHECKS, CheckSpec, compile_plan, register_check
from ladybug.data.checks.report import CheckReport, CheckResult, DataCheckError, Status
from ladybug.data.checks.runner import run_checks
from ladybug.data.checks import image, labels, resolution, split  # noqa: F401  导入即注册

__all__ = ["CHECKS", "CheckReport", "CheckResult", "CheckSpec", "DataCheckError", "Finding", "Severity",
        "Status", "compile_plan", "error", "info", "preview", "register_check", "run_checks", "warning"]

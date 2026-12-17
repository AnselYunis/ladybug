# -*- coding: utf-8 -*-
# 文件：src/ladybug/data/cli_run.py
# 作用：命令行里“真正干活”的两个命令。日常流程：
#
#   1. inspect   看报告；报告指出的样本会附一段 exclude 草稿
#   2. 审核      逐个看那些样本：要剔除的，在 datasets.yaml 的 exclude 里写明原因；不该剔除的，去修数据或改配置
#   3. prepare   按清单剔除 → 检查 → 划分 → 写产物。还有没处理的问题就停下，再回到第 1 步

from ladybug.common.paths import rel
from ladybug.common.run_dir import start_run
from ladybug.common.yaml_io import dump_yaml
from ladybug.data.artifacts import describe
from ladybug.data.checks import DataCheckError
from ladybug.data.config import get_dataset
from ladybug.data.pipeline import inspect, prepare
from ladybug.data.review import exclusion_draft
from ladybug.data.splitters import SplitRefused

__all__ = ["cmd_inspect", "cmd_prepare"]


def _show_draft(logger, cfg, reports) -> None:
    if draft := exclusion_draft(reports, cfg.exclude):
        logger.info(f"报告指出的样本 → exclude 草稿（逐个看过再决定；要剔除的写明原因，"
                    f"粘到 {rel(cfg.source)} 的 datasets.{cfg.name} 下面）：\n{draft}")


def cmd_inspect(args) -> int:
    cfg = get_dataset(args.dataset)
    run, logger = start_run("inspect", dataset=cfg.name)
    _, report = inspect(cfg)
    dump_yaml(run.file("checks.yaml"), {"dataset": cfg.name, "reports": [report.to_dict()]})
    logger.info(f"检查报告：{rel(run.file('checks.yaml'))}")
    _show_draft(logger, cfg, [report])
    return 0 if report.ok else 1


def cmd_prepare(args) -> int:
    cfg = get_dataset(args.dataset)
    run, logger = start_run("prepare", dataset=cfg.name)
    try:
        result = prepare(cfg, seed=args.seed)
    except (DataCheckError, SplitRefused) as e:
        logger.error(f"{e}\n没有写产物；上一次成功的产物（如果有）原样保留")
        if isinstance(e, DataCheckError):
            dump_yaml(run.file("checks_failed.yaml"), e.report.to_dict())
            _show_draft(logger, cfg, [e.report])
        return 1
    report = {"output": rel(result.output_dir), "snapshot": describe(result.snapshot),
            "mean": result.mean, "std": result.std}
    dump_yaml(run.file("prepare_report.yaml"), report)
    logger.info("数据准备完成")
    return 0

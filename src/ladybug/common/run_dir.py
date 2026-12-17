#!/usr/bin/env python
# @File       : run_dir.py
# @Path       : ladybug/src/ladybug/common/run_dir.py
# @Project    : ladybug
# @Author     : Matri
# @Date       : 2026-12-08 08:15:45
# @Version    : v1.0.0
# @Description: 每次运行要做的三件事组合起来，起名字，创建产物目录，装载日志
# @ChangeLog:
#   2026-12-08 08:15:45 | Matri | v1.0.0 | 初始化创建

import logging
from dataclasses import dataclass
from pathlib import Path

from ladybug.common.logger import get_logger
from ladybug.common.naming import new_run_id, run_stem, safe_part
from ladybug.common.paths import LOGGING_DIR, RUNS_DIR, ensure_dirs, rel


@dataclass
class Run:
    stage: str  # 属于什么阶段train / eval / predict
    run_id: str
    stem: str
    dir: Path  # 产物的目录

    def file(self, name: str) -> Path:
        """产物目录里面某个文件的完成路径"""
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        return path


def start_run(
    stage: str, model: str | None = None, dataset: str | None = None, log_level: int = logging.INFO
) -> tuple[Run, logging.Logger]:
    """开始一次运行。dataset / model 写进运行名和日志文件名。"""
    ensure_dirs()
    base_id = new_run_id()

    # 目录名 = 时间 + 数据集 + 模型：翻 runs/ 时不用打开文件就知道这是谁训的谁。
    # （steel-defect 的目录只有时间，复盘时"分不出模型和数据集"就是从这儿来的）
    base_name = "_".join(safe_part(p) for p in (base_id, dataset, model) if p)

    # 极少数的情况，同一秒启动了两次，名字撞了，加后缀去重
    run_id, name, n = base_id, base_name, 1
    while (RUNS_DIR / stage / name).exists():
        n += 1
        run_id = f"{base_id}-{n}"
        name = f"{base_name}-{n}"

    stem = run_stem(stage, run_id, dataset, model)
    run_dir = RUNS_DIR / stage / name
    run_dir.mkdir(parents=True, exist_ok=True)

    # 日志文件名由 run_stem 自己拼 stage/时间/数据集/模型，所以这里传 run_id 而不是 name，
    # 否则数据集与模型在日志名里会出现两次
    logger = get_logger(
        LOGGING_DIR, log_type=stage, model_name=model, run_id=run_id, dataset_name=dataset, log_level=log_level
    )
    logger.info(f"本次运行： {stem}")
    logger.info(f"产物目录: {rel(run_dir)}")
    return Run(stage, run_id, stem, run_dir), logger


if __name__ == "__main__":
    run, logger = start_run("测试阶段", model="resnet18", dataset="ladybug")
    path = run.file("hello.txt")
    path.write_text("产出就写在这里", encoding="utf-8")
    logger.info(f"文件写入完成：{rel(path)}")

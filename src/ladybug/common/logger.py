#!/usr/bin/env python
# @File       : logger.py
# @Path       : ladybug/ladybug/common/logger.py
# @Project    : ladybug
# @Author     : Matri
# @Date       : 2026-12-07 15:37:26
# @Version    : v1.0.0
# @Description:
# @ChangeLog:
#   2026-12-07 15:37:26 | Matri | v1.0.0 | 初始化创建
import logging
import platform
import sys
from datetime import datetime
from pathlib import Path

from colorlog import ColoredFormatter

from ladybug.common.naming import run_stem

ROOT_LOGGER_NAME: str = "ladybug"


def get_logger(
    base_path: Path,
    log_type: str = "general",
    model_name: str | None = None,
    temp_log: bool = False,
    encoding: str = "utf-8",
    log_level: int = logging.INFO,
    logger_name: str = ROOT_LOGGER_NAME,
    run_id: str | None = None,
    dataset_name: str | None = None,
) -> logging.Logger:
    """
    :param base_path: 日志的根目录
    :param log_type: 阶段的名字
    :param model_name: 模型的名字
    :param temp_log: 临时目录名
    :param encoding:
    :param log_level: 记录的最低级别
    :param logger_name: 要装handler的logger名
    :param run_id: 运行编号
    :param dataset_name: 数据集名
    :return:
    """
    logger = logging.getLogger(logger_name)

    for old_handler in list(logger.handlers):
        logger.removeHandler(old_handler)
        old_handler.close()
    logger.setLevel(log_level)
    logger.propagate = False

    # 1. 日志的目录
    log_dir: Path = base_path / log_type
    log_dir.mkdir(parents=True, exist_ok=True)

    # 2. 日志的文件名
    if run_id:
        stem = run_stem(
            stage=("temp" if temp_log else log_type),
            run_id=run_id,
            dataset=dataset_name,
            model=model_name,
        )
        log_file = log_dir / f"{stem}.log"
    else:
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")[:19]
        prefix = "temp" if temp_log else log_type.replace("_", "-")
        filename_parts = [prefix, timestamp]
        if model_name:
            safe_model = "".join(c if c.isalnum() or c in "_-" else "_" for c in model_name)
            filename_parts.append(safe_model)
        log_file = log_dir / f"{'_'.join(filename_parts)}.log"

    # 3. 文件handler： 完成的格式
    file_formatter = logging.Formatter(
        fmt="%(asctime)s - %(name)s - %(levelname)-8s - %(filename)s:%(lineno)d - %(funcName)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    file_handler = logging.FileHandler(log_file, encoding=encoding)
    file_handler.setLevel(log_level)
    file_handler.setFormatter(file_formatter)
    logger.addHandler(file_handler)

    # 4。控制台日志的样式
    console_formatter = ColoredFormatter(
        "%(log_color)s%(asctime)s%(reset)s "
        "%(log_color)s[%(levelname)-8s]%(reset)s "
        "%(cyan)s%(filename)-18s%(reset)s:"
        "%(blue)s%(lineno)-4d%(reset)s "
        "%(log_color)s│ %(message)s%(reset)s",
        datefmt="%H:%M:%S",
        log_colors={
            "DEBUG": "white",
            "INFO": "green",
            "WARNING": "yellow",
            "ERROR": "red",
            "CRITICAL": "bold_red,bg_white",
        },
        style="%",
    )

    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(log_level)
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)

    # 日志启动时的信息
    logger.info("日志系统初始化完成")
    logger.info(f"运行环境: {platform.system()} {platform.release()} | Python {platform.python_version()}")
    logger.info(f"阶段类型: {log_type}")
    logger.info(f"日志文件: {log_file}")
    logger.info(f"日志级别: {logging.getLevelName(log_level)}")
    logger.info(f"模型名称: {model_name or '无'}")
    logger.info("=" * 60)

    return logger


if __name__ == "__main__":
    from ladybug.common.paths import LOGGING_DIR

    logger = get_logger(base_path=LOGGING_DIR, log_type="log_test")

    # 写一些日志
    child = logging.getLogger("ladybug.demo.module")
    child.debug("这是Debug日志")
    child.info("这是Info级别的日志")
    child.warning("这是警告级别的日志")
    child.error("这是某个错误记录的日志")

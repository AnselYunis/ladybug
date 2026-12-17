# -*- coding: utf-8 -*-
# 文件：src/ladybug/data/__init__.py
# 作用：数据模块。各部分互相独立，靠“标准表”和“快照”两份约定连起来：
#
#   table.py        标准表：path / class_name / label（/ source_split）
#   layouts/        各种组织形式 → 标准表                         注册表 LAYOUTS
#   fingerprint.py  内容哈希、指纹
#   snapshot.py     快照：冻结 + 核对读；derive.py 派生（剔除、划分）
#   checks/         数据检查，注册、聚合执行                       注册表 CHECKS
#   splitters.py    划分方法                                       注册表 SPLITTERS
#   stats.py        训练集均值 / 标准差
#   config*.py      configs/datasets.yaml → DatasetConfig
#   steps.py        流水线的三个步骤；pipeline.py 编排；artifacts.py 产物的读写
#   cli.py          命令行：uv run python -m ladybug.data {list|checks|inspect|prepare}
#
# 常用：
#   from ladybug.data import get_dataset, load_prepared
#   snap = load_prepared(get_dataset("ladybug")); train = snap.part("train")

from ladybug.data.config import get_dataset, load_datasets
from ladybug.data.pipeline import inspect, load_prepared, prepare

__all__ = ["get_dataset", "load_datasets", "prepare", "inspect", "load_prepared"]

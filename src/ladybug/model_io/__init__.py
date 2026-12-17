# 文件：src/ladybug/model_io/__init__.py
# 作用：模型包的读写 + 预处理方案。train 写它，evaluate / infer 读它，别的一概不管。
#
#   训练  → write: save_checkpoint(权重 + 模型名/参数 + 预处理方案 + 数据记录 + 来历)
#   评估  → read : read_checkpoint → check_same_data → model_from_checkpoint
#   推理  → read : read_checkpoint → model_from_checkpoint，预处理方案原样用
#
# 这一层只往下依赖 common（路径、时间）和 data（快照、指纹）、models（清单与建模），
# 不反向依赖 train / evaluate / infer —— 谁都可以 import 它，它不 import 谁。

from ladybug.model_io.checkpoint import (
    CKPT_FORMAT,
    CKPT_NAME,
    DataMismatch,
    check_same_data,
    data_record,
    find_latest_checkpoint,
    model_from_checkpoint,
    read_checkpoint,
    save_checkpoint,
)
from ladybug.model_io.plan import IMAGENET_MEAN, IMAGENET_STD, preprocess_plan

__all__ = [
    "CKPT_FORMAT",
    "CKPT_NAME",
    "DataMismatch",
    "check_same_data",
    "data_record",
    "find_latest_checkpoint",
    "model_from_checkpoint",
    "read_checkpoint",
    "save_checkpoint",
    "IMAGENET_MEAN",
    "IMAGENET_STD",
    "preprocess_plan",
]

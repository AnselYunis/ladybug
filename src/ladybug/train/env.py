# 文件：src/ladybug/train/env.py
# 作用：两件每次训练都要做、又容易写漏的小事：选设备、固定随机种子。

import logging
import random

import numpy as np
import torch

__all__ = ["pick_device", "describe_device", "set_seed"]

logger = logging.getLogger(__name__)


def pick_device(name: str = "auto") -> str:
    """auto：有 NVIDIA 显卡用 cuda，苹果 M 系列芯片用 mps，否则 cpu。也可以直接指定。"""
    if name != "auto":
        return name
    if torch.cuda.is_available():
        return "cuda"
    if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def describe_device(device: str) -> str:
    return f"cuda（{torch.cuda.get_device_name(0)}）" if device == "cuda" else device


def set_seed(seed: int = 42) -> None:
    """同样的种子 → 同样的初始权重、同样的打乱顺序。（GPU 上个别算子仍有极小的随机性，属正常）"""
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    logger.info(f"随机种子: {seed}")

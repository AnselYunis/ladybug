# 文件：src/ladybug/train/session.py
# 作用：一次训练要用到的所有东西，按设置一次准备好：设备、预处理方案、数据、模型、优化器。
#       训练循环（fit.py）只管“跑”，不管这些东西从哪来。

import logging
from dataclasses import dataclass
from typing import Any

import torch
import torch.nn as nn

from ladybug.model_io import preprocess_plan
from ladybug.models import ModelInfo, build_model
from ladybug.train.dataset import TrainingData, build_loaders
from ladybug.train.env import describe_device, pick_device, set_seed

__all__ = ["TrainSettings", "Session", "open_session"]

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class TrainSettings:
    """命令行解析之后的训练设置。None 表示“用模型清单里的推荐值 / 建模函数的默认值”。"""

    epochs: int = 20
    batch_size: int | None = None
    lr: float | None = None
    pretrained: bool | None = None
    freeze: bool = False
    patience: int = 0  # 验证准确率连续多少轮没提升就停；0 = 不提前停
    amp: bool | None = None  # None = 有 NVIDIA 显卡就开
    workers: int = 0
    device: str = "auto"
    seed: int = 42


@dataclass
class Session:
    info: ModelInfo
    data: TrainingData
    settings: TrainSettings
    device: str
    amp: bool
    lr: float
    batch_size: int
    options: dict[str, Any]  # 传给建模函数的可选参数（只放命令行里明确写了的）
    plan: dict[str, Any]
    loaders: dict
    model: nn.Module
    optimizer: torch.optim.Optimizer
    scheduler: Any
    scaler: torch.amp.GradScaler


def open_session(info: ModelInfo, data: TrainingData, s: TrainSettings) -> Session:
    set_seed(s.seed)
    device = pick_device(s.device)
    amp = (device == "cuda") if s.amp is None else (s.amp and device == "cuda")
    lr, batch_size = s.lr or info.lr, s.batch_size or info.batch_size
    options = {}  # 只把命令行里明确写了的传给建模函数
    if s.pretrained is not None:
        options["pretrained"] = s.pretrained
    if s.freeze:
        options["freeze"] = True
    logger.info(
        f"设备 {describe_device(device)} | 模型 {info.name}：{info.description} | lr {lr:g} | "
        f"batch {batch_size} | 混合精度 {'开' if amp else '关'} | 建模参数 {options or '默认'}"
    )

    plan = preprocess_plan(info, data.meta["normalize"])
    loaders = build_loaders(data.snapshot, plan, batch_size, s.workers, device)
    model = build_model(info.name, len(data.snapshot.classes), **options).to(device)
    trainable = [p for p in model.parameters() if p.requires_grad]  # 冻结的参数不交给优化器
    logger.info(
        f"参数量 {sum(p.numel() for p in model.parameters()):,}（要训练的 {sum(p.numel() for p in trainable):,}）"
    )
    optimizer = torch.optim.AdamW(trainable, lr=lr, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=s.epochs)  # 余弦退火
    return Session(
        info,
        data,
        s,
        device,
        amp,
        lr,
        batch_size,
        options,
        plan,
        loaders,
        model,
        optimizer,
        scheduler,
        torch.amp.GradScaler("cuda", enabled=amp),
    )

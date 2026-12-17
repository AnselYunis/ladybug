#!/usr/bin/env python
# @File       : _torchvision.py
# @Path       : ladybug/src/ladybug/models/zoo/_torchvision.py
# @Project    : ladybug
# @Author     : Matri
# @Date       : 2026-12-08 14:41:05
# @Version    : v1.0.0
# @Description: 用torchvision中几个现成的模型文件，方便快速使用
# @ChangeLog:
#   2026-12-08 14:41:05 | Matri | v1.0.0 | 初始化创建
import logging
from collections.abc import Callable

import torch.nn as nn
import torchvision.models as tvm

logger = logging.getLogger(__name__)


def load_torchvision(arch: str, pretrained: bool, **random_init_kwargs) -> nn.Module:
    """
    取torchvision里面名字叫arch的网络比如 vgg16
    """
    build = getattr(tvm, arch)
    if pretrained:
        try:
            model = build(weights="DEFAULT")
            logger.info(f"{arch}: 已加载 ImageNet 预训练权重")
            return model
        except Exception as e:
            logger.warning(f"{arch}: 预训练权重加载失败,改为随机初始化,效果会差很多: {e}")
    return build(weights=None, **random_init_kwargs)


def freeze_all(model: nn.Module) -> None:
    for p in model.parameters():
        p.requires_grad = False


def check_freeze(name: str, pretrained: bool, freeze: bool) -> None:
    if freeze and not pretrained:
        logger.warning(f"{name}:冻结了一个随机初始化的主干-它没学过任何东西,只训练输出层会很差")


def make_builder(arch: str, replace_head: Callable[[nn.Module, int], None]) -> Callable[..., nn.Module]:
    """为 torchvision 里的某个网络造一个建模函数（签名统一为 num_classes / pretrained / freeze）。

    各家族只有“分类头叫什么、怎么换”不一样，由 replace_head(model, num_classes) 负责；
    加载权重、冻结主干这些共同步骤都在这里，不用每个家族文件各抄一份。
    冻结在换头之前：新换上的分类头总是可训练的。
    """

    def builder(num_classes: int = 6, pretrained: bool = True, freeze: bool = False) -> nn.Module:
        check_freeze(arch, pretrained, freeze)
        model = load_torchvision(arch, pretrained)
        if freeze:
            freeze_all(model)
        replace_head(model, num_classes)
        return model

    builder.__name__ = builder.__qualname__ = f"build_{arch}"
    builder.__doc__ = f"torchvision 的 {arch}，可选 ImageNet 预训练，分类头换成 num_classes 类"
    return builder


if __name__ == "__main__":
    pass

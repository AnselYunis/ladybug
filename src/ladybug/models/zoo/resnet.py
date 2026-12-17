#!/usr/bin/env python
# @File       : resnet.py
# @Path       : ladybug/src/ladybug/models/zoo/resnet.py
# @Project    : ladybug
# @Author     : Matri
# @Date       : 2026-12-08 15:00:00
# @Version    : v1.0.0
# @Description: ResNet家族 2015年
# @ChangeLog:
#   2026-12-08 15:00:00 | Matri | v1.0.0 | 初始化创建

import torch.nn as nn

from ladybug.models.registry import register_model
from ladybug.models.zoo._torchvision import make_builder


def _replace_head(model: nn.Module, num_classes: int) -> None:
    # ResNet 的分类头叫 fc（不像 VGG 叫 classifier）。in_features：18/34 是 512，50 及以上是 2048
    model.fc = nn.Linear(model.fc.in_features, num_classes)


# 只登记清单里用到的三个版本：18/34 用 BasicBlock，50 用 Bottleneck。
# 输入规格（3×224×224，ImageNet 归一化）、推荐超参写在 configs/models.yaml；
# 想再加 resnet101 之类，在这里补一行、在清单里补一段即可（不用改训练代码）。
_RESNET = (
    "resnet18",
    "resnet34",
    "resnet50",
)

for arch in _RESNET:
    register_model(arch)(make_builder(arch, _replace_head))


if __name__ == "__main__":
    pass

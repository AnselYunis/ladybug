#!/usr/bin/env python
# @File       : mobilenet_v3.py
# @Path       : ladybug/src/ladybug/models/zoo/mobilenet_v3.py
# @Project    : ladybug
# @Author     : Matri
# @Date       : 2026-12-08 15:30:00
# @Version    : v1.0.0
# @Description: MobileNetV3家族 2019年
# @ChangeLog:
#   2026-12-08 15:30:00 | Matri | v1.0.0 | 初始化创建

import torch.nn as nn

from ladybug.models.registry import register_model
from ladybug.models.zoo._torchvision import make_builder


def _replace_head(model: nn.Module, num_classes: int) -> None:
    # MobileNetV3 的分类头是 Sequential，最后一层是 Linear
    model.classifier[-1] = nn.Linear(model.classifier[-1].in_features, num_classes)


# MobileNetV3 两个版本：large（精度优先）/ small（速度优先），带 SE + hard-swish
# 每个版本的说明、输入规格（3×224×224，ImageNet 归一化）、推荐超参都写在 configs/models.yaml；
# 不想用某个版本，在那里写 enabled: false，不用改这里。
_MOBILENET_V3 = (
    "mobilenet_v3_large",
    "mobilenet_v3_small",
)

for arch in _MOBILENET_V3:
    register_model(arch)(make_builder(arch, _replace_head))


if __name__ == "__main__":
    pass

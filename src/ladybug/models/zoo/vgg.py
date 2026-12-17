#!/usr/bin/env python
# @File       : vgg.py
# @Path       : ladybug/src/ladybug/models/zoo/vgg.py
# @Project    : ladybug
# @Author     : Matri
# @Date       : 2026-12-08 14:50:44
# @Version    : v1.0.0
# @Description: VGG家族 2014年
# @ChangeLog:
#   2026-12-08 14:50:44 | Matri | v1.0.0 | 初始化创建

import torch.nn as nn

from ladybug.models.registry import register_model
from ladybug.models.zoo._torchvision import make_builder


def _replace_head(model: nn.Module, num_classes: int) -> None:
    # VGG 的分类头是 Sequential，最后一层是 Linear
    model.classifier[-1] = nn.Linear(model.classifier[-1].in_features, num_classes)


# 只登记清单里用到的两个版本：VGG-11 与 VGG-16（都很大，只作对照）。
# 输入规格（3×224×224，ImageNet 归一化）、推荐超参写在 configs/models.yaml；
# 想再加 vgg13/19，在这里补一行、在清单里补一段即可。
_VGG = (
    "vgg11",
    "vgg16",
)

for arch in _VGG:
    register_model(arch)(make_builder(arch, _replace_head))


if __name__ == "__main__":
    pass

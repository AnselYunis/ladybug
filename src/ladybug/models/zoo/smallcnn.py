#!/usr/bin/env python
# @File       : smallcnn.py
# @Path       : ladybug/src/ladybug/models/zoo/smallcnn.py
# @Project    : ladybug
# @Description: 从零训练的小 CNN（本组新增），输入 96×96 三通道
#
# 为什么要有它：基础要求里"1 个从零训练的小 CNN + 至少 1 个预训练迁移模型"，
# 两条路各自能说明一件事——迁移学习在 2200 张上能到什么程度，从零训练又差多少。
# 它也是整条链路（prepare → train → evaluate → predict）的冒烟测试模型：CPU 上几分钟跑完。
#
# 结构：4 个"卷积 + BN + ReLU + 池化"块，全局平均池化后接一个线性层。
# 参数约 31.6 万（ResNet-18 的 1/35），目的是"跑得动、看得清"，不追求精度。

import torch.nn as nn

from ladybug.models.registry import register_model


@register_model("smallcnn")
def build_smallcnn(num_classes: int = 10) -> nn.Module:
    """SmallCNN（2026），从零训练，输入 96×96 三通道"""

    def block(cin: int, cout: int) -> nn.Sequential:
        return nn.Sequential(
            nn.Conv2d(cin, cout, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(cout),
            nn.ReLU(inplace=True),
            nn.MaxPool2d(2),
        )

    return nn.Sequential(
        block(3, 32),  # 96 → 48
        block(32, 64),  # 48 → 24
        block(64, 128),  # 24 → 12
        block(128, 192),  # 12 → 6
        nn.AdaptiveAvgPool2d(1),
        nn.Flatten(),
        nn.Dropout(0.2),
        nn.Linear(192, num_classes),
    )


if __name__ == "__main__":
    pass

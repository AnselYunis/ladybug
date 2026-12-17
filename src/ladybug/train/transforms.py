#!/usr/bin/env python
# @File       : transforms.py
# @Path       : ladybug/src/ladybug/train/transforms.py
# @Project    : ladybug
# @Author     : Matri
# @Date       : 2026-12-10 15:40:35
# @Version    : v1.0.0
# @Description:
# @ChangeLog:
#   2026-12-10 15:40:35 | Matri | v1.0.0 | 初始化创建
import torch
from PIL import Image
from torchvision.transforms import v2

__all__ = ["to_model_image", "build_transforms"]


def to_model_image(image: Image.Image, plan: dict) -> Image.Image:
    image = image.convert(plan["data_mode"])
    return image.convert("RGB") if plan["in_channels"] == 3 else image


def build_transforms(plan: dict, train: bool) -> v2.Compose:
    size = plan["image_size"]
    steps = [v2.ToImage(), v2.Resize((size, size), antialias=True)]
    if train:  # 随机增强只在训练时用
        steps += [
            v2.RandomHorizontalFlip(),
            v2.RandomVerticalFlip(),
            v2.RandomRotation(10, fill=plan["fill"]),  # ±10°，空角用平均灰度填
            v2.ColorJitter(brightness=0.2, contrast=0.2),
        ]
    steps += [
        v2.ToDtype(torch.float32, scale=True),  # 0～255 → 0～1
        v2.Normalize(plan["mean"], plan["std"]),
    ]  # (像素 − 均值) / 标准差
    if train:
        steps.append(v2.RandomErasing(p=0.25, scale=(0.02, 0.08)))  # 要求浮点张量，所以放最后
    return v2.Compose(steps)


if __name__ == "__main__":
    pass

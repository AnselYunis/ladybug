# 文件：tests/unit/test_plan.py
# 作用：预处理方案 = 模型声明 × 数据统计。这里不建网络、不读图，只验算这份方案：
#       同一份模型声明和同一份数据统计，永远得到同一份方案——训练、评估、推理因此不会各算各的。

import pytest

from ladybug.model_io import IMAGENET_MEAN, IMAGENET_STD, preprocess_plan
from ladybug.models import ModelInfo

NORMALIZE = {"from_split": "train", "channels": 3, "mean": [0.47, 0.42, 0.35], "std": [0.23, 0.22, 0.21]}


def info(**kw) -> ModelInfo:
    base = dict(
        name="demo",
        family="demo",
        module="ladybug.models.zoo.demo",
        enabled=True,
        description="测试用",
        in_channels=3,
        input_size=224,
        norm="imagenet",
        lr=1e-4,
        batch_size=32,
    )
    return ModelInfo(**{**base, **kw})


def test_imagenet_model_uses_imagenet_stats() -> None:
    plan = preprocess_plan(info(norm="imagenet"), NORMALIZE)
    assert plan["mean"] == IMAGENET_MEAN and plan["std"] == IMAGENET_STD
    assert plan["image_size"] == 224 and plan["data_mode"] == "RGB" and plan["in_channels"] == 3


def test_dataset_norm_uses_training_stats() -> None:
    plan = preprocess_plan(info(norm="dataset", input_size=96), NORMALIZE)
    assert plan["mean"] == NORMALIZE["mean"] and plan["std"] == NORMALIZE["std"]
    assert plan["image_size"] == 96
    assert plan["fill"] == round(NORMALIZE["mean"][0] * 255)


def test_gray_data_fed_to_three_channel_model_repeats_stats() -> None:
    gray = {"from_split": "train", "channels": 1, "mean": [0.5], "std": [0.2]}
    plan = preprocess_plan(info(norm="dataset"), gray)
    assert plan["mean"] == [0.5, 0.5, 0.5] and plan["std"] == [0.2, 0.2, 0.2]
    assert plan["data_mode"] == "L"


def test_one_channel_model_rejects_color_data() -> None:
    with pytest.raises(ValueError, match="单通道"):
        preprocess_plan(info(in_channels=1), NORMALIZE)


def test_unsupported_channel_count_is_rejected() -> None:
    with pytest.raises(ValueError, match="只支持 1 或 3"):
        preprocess_plan(info(in_channels=4), NORMALIZE)

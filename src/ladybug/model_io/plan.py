# 文件：src/ladybug/model_io/plan.py
# 作用：预处理方案 = “模型要什么输入”（models.yaml）× “数据长什么样”（prepare 的产物）。
#
#   plan = preprocess_plan(get_model_info("resnet18"), meta["normalize"])
#   → {"in_channels": 3, "image_size": 224, "data_mode": "RGB",
#      "norm": "imagenet", "mean": [...], "std": [...], "fill": 128}
#
# 这份方案写进模型包，评估、推理原样取出来用：训练和推理的处理一模一样，不需要谁再判断"如果是 VGG 就……"。

from typing import Any

from ladybug.models import ModelInfo

__all__ = ["preprocess_plan", "IMAGENET_MEAN", "IMAGENET_STD", "CHANNEL_MODES"]

IMAGENET_MEAN = [0.485, 0.456, 0.406]  # ImageNet 预训练的网络，训练时输入就是按这组数归一化的
IMAGENET_STD = [0.229, 0.224, 0.225]
CHANNEL_MODES = {1: "L", 3: "RGB"}


def preprocess_plan(model: ModelInfo, normalize: dict[str, Any]) -> dict[str, Any]:
    """normalize：snapshot.yaml 里的那一段（channels、mean、std，只用训练集算的）。"""
    data_channels = normalize["channels"]
    if model.in_channels not in CHANNEL_MODES:
        raise ValueError(f"模型 {model.name} 声明了 in_channels={model.in_channels}，只支持 1 或 3")
    if model.in_channels == 1 and data_channels == 3:
        raise ValueError(f"{model.name} 要单通道输入，但数据是三通道的：换一个 in_channels: 3 的模型")
    if model.norm == "imagenet":  # 预训练网络：照预训练时的均值方差来，权重才“认得”输入
        mean, std = list(IMAGENET_MEAN), list(IMAGENET_STD)
    elif data_channels == model.in_channels:
        mean, std = list(normalize["mean"]), list(normalize["std"])
    else:  # 灰度数据喂三通道模型：R=G=B，均值方差复制三份
        mean, std = normalize["mean"] * 3, normalize["std"] * 3
    return {
        "in_channels": model.in_channels,
        "image_size": model.input_size,
        "data_mode": CHANNEL_MODES[data_channels],
        "norm": model.norm,
        "mean": mean,
        "std": std,
        "fill": int(round(normalize["mean"][0] * 255)),
    }  # 旋转后空出来的角，用平均灰度填

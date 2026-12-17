# 文件：src/ladybug/infer/predictor.py
# 作用：推理的“发动机”。输入一张 BGR 的 numpy 图（OpenCV 的格式，frame_source 每一帧的 frame.image），
#       输出 {"index": 3, "code": "PS", "name": "麻点", "prob": 0.97, "probs": [...]}。
#
# 它不关心图从哪来（交给 frame_source），也不关心是哪个模型：模型名、预处理方案、类别表全从模型包里读。
# 预处理和训练时的“验证集处理”是同一个函数、同一份方案 → 训练和推理一模一样。
#
# 批量：predict_batch(多张图) 把多张图叠成一个 batch 只做一次前向，文件夹 / 多图时明显更快（GPU 上尤其明显）。
#       每张图的预处理和单张时完全相同，所以单张、批量的结果一致（测试里有核对）。

import cv2
import numpy as np
import torch
from PIL import Image

from ladybug.model_io import model_from_checkpoint
from ladybug.train.transforms import build_transforms, to_model_image

__all__ = ["Predictor"]


class Predictor:
    def __init__(self, ckpt: dict, device: str = "cpu"):
        self.device = device
        self.model = model_from_checkpoint(ckpt, device)
        self.classes: list[str] = ckpt["data"]["classes"]
        self.names: dict[str, str] = ckpt["data"]["display_names"]
        self.plan = ckpt["plan"]
        self.transform = build_transforms(self.plan, train=False)

    def _to_tensor(self, bgr: np.ndarray) -> torch.Tensor:
        """BGR 图 → (C, H, W) 张量（还在 CPU 上）。先变成 PIL 图（训练时 Dataset 给 transform 的也是 PIL 图）。"""
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB) if bgr.ndim == 3 else bgr
        image = to_model_image(Image.fromarray(rgb), self.plan)
        return self.transform(image)

    def preprocess(self, bgr: np.ndarray) -> torch.Tensor:
        """一张 BGR 图 → 模型输入 (1, C, H, W)。"""
        return self._to_tensor(bgr).unsqueeze(0).to(self.device)

    def preprocess_batch(self, images: list[np.ndarray]) -> torch.Tensor:
        """多张 BGR 图 → (N, C, H, W)。先在 CPU 上叠好，再一次性搬到设备上（比逐张搬快）。"""
        return torch.stack([self._to_tensor(bgr) for bgr in images]).to(self.device)

    @torch.inference_mode()  # 比 no_grad 更省：连版本计数都不记
    def infer_batch(self, x: torch.Tensor) -> np.ndarray:
        """(N, C, H, W) → (N, 类别数) 的概率。"""
        return torch.softmax(self.model(x), dim=1).cpu().numpy()

    def infer(self, x: torch.Tensor) -> np.ndarray:
        return self.infer_batch(x)[0]

    def decode(self, probs: np.ndarray) -> dict:
        idx = int(np.argmax(probs))
        code = self.classes[idx]
        return {
            "index": idx,
            "code": code,
            "name": self.names.get(code, code),
            "prob": float(probs[idx]),
            "probs": probs,
        }

    def __call__(self, bgr: np.ndarray) -> dict:
        return self.decode(self.infer(self.preprocess(bgr)))

    def predict_batch(self, images: list[np.ndarray]) -> list[dict]:
        if not images:
            return []
        return [self.decode(p) for p in self.infer_batch(self.preprocess_batch(images))]

    def warmup(self) -> None:
        """空跑一次前向。第一次推理要初始化算子（GPU 上还有 cuDNN 选算法），提前做掉，界面上第一张图就不卡。"""
        size, ch = self.plan["image_size"], self.plan["in_channels"]
        self.infer(torch.zeros(1, ch, size, size, device=self.device))

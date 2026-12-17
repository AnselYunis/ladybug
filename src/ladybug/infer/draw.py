# 文件：src/ladybug/infer/draw.py
# 作用：把预测结果写到图上。cv2.putText 不支持中文，图上写类别代码（如 PS），中文名写在日志和 csv 里。

from pathlib import Path

import cv2
import numpy as np

__all__ = ["draw_result", "save_image"]

# 每类一个颜色，顺序和类别表一致。OpenCV 的颜色是 (蓝, 绿, 红)
COLORS = [(75, 25, 230), (48, 130, 245), (25, 225, 255), (75, 180, 60), (240, 50, 230), (200, 130, 0)]


def draw_result(img: np.ndarray, result: dict, fps: float | None = None) -> np.ndarray:
    """左上角写“类别 概率”，左下角写 FPS。会修改传入的图，调用方先 .copy()。"""
    h, w = img.shape[:2]
    scale = max(w, h) / 600  # 字号随图片大小变
    thick = max(1, int(scale * 2))
    text = f"{result['code']} {result['prob']:.2f}"
    (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale, thick)
    cv2.rectangle(img, (0, 0), (tw + 10, th + 14), COLORS[result["index"] % len(COLORS)], -1)
    cv2.putText(img, text, (5, th + 6), cv2.FONT_HERSHEY_SIMPLEX, scale, (255, 255, 255), thick)
    if fps:
        cv2.putText(img, f"FPS {fps:.1f}", (5, h - 10), cv2.FONT_HERSHEY_SIMPLEX, scale * 0.8, (0, 255, 0), thick)
    return img


def save_image(path, img: np.ndarray) -> None:
    """cv2.imwrite 在 Windows 上遇到中文路径会悄悄失败；先编码成字节再写文件。"""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    ok, buf = cv2.imencode(".jpg", img)
    if ok:
        buf.tofile(str(path))

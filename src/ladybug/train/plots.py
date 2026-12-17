# 文件：src/ladybug/train/plots.py
# 作用：训练曲线、混淆矩阵，存成 png。图上的字用英文：matplotlib 默认字体不带中文，会变成方框。

import matplotlib

matplotlib.use("Agg")  # 只存图不弹窗；必须在 import pyplot 之前设置
import matplotlib.pyplot as plt  # noqa: E402

plt.rcParams["font.family"] = ["Times New Roman", "STsong"]
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

__all__ = ["plot_curves", "plot_confusion"]


def plot_curves(metrics_csv, out_png) -> None:
    """左边损失、右边准确率；训练集和验证集各一条线。"""
    df = pd.read_csv(metrics_csv, encoding="utf-8-sig")
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for ax, key in zip(axes, ("loss", "acc"), strict=False):
        ax.plot(df["epoch"], df[f"train_{key}"], label="train")
        ax.plot(df["epoch"], df[f"val_{key}"], label="val")
        ax.set_title(key)
        ax.set_xlabel("epoch")
        ax.legend()
        ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_png, dpi=120)
    plt.close(fig)


def plot_confusion(cm: np.ndarray, classes: list[str], out_png) -> None:
    """行是真实类别，列是预测类别，格子里写数量。"""
    fig, ax = plt.subplots(figsize=(5.5, 5))
    ax.imshow(cm, cmap="Blues")
    ax.set_xticks(range(len(classes)), classes)
    ax.set_yticks(range(len(classes)), classes)
    ax.set_xlabel("predicted")
    ax.set_ylabel("true")
    for i in range(len(classes)):
        for j in range(len(classes)):
            ax.text(
                j, i, int(cm[i, j]), ha="center", va="center", color="white" if cm[i, j] > cm.max() / 2 else "black"
            )
    fig.tight_layout()
    fig.savefig(out_png, dpi=120)
    plt.close(fig)

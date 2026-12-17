# 文件：src/ladybug/train/loops.py
# 作用：训练一轮、评估、预测全部。逻辑和课上一样，多了两样东西：
#   1. 分段计时：取数据 / 搬到设备 / 前向 / 反向+更新，各占多少（“先量再改”）；
#   2. 混合精度（只在 NVIDIA 显卡上开）。amp=False 时 autocast 和 GradScaler 什么都不做，CPU 走同一份代码。

import time

import numpy as np
import torch

from ladybug.common.perf import StageTimer

__all__ = ["train_one_epoch", "evaluate", "predict_all"]


def train_one_epoch(model, loader, loss_fn, optimizer, device, perf: StageTimer, scaler, amp: bool = False):
    """训练一轮，返回 (平均损失, 准确率)。各段耗时累加进 perf。"""
    model.train()
    device_type = "cuda" if str(device).startswith("cuda") else "cpu"
    total_loss, correct, n = 0.0, 0, 0
    batches = iter(loader)
    while True:
        t0 = time.perf_counter()  # “等下一批”没法用 with 包住 for 循环头，手动掐表
        batch = next(batches, None)
        if batch is None:
            break
        perf.add("取数据", time.perf_counter() - t0)
        x, y = batch
        with perf.stage("搬到设备"):
            x, y = x.to(device, non_blocking=True), y.to(device, non_blocking=True)
        with perf.stage("前向"):
            with torch.autocast(device_type=device_type, enabled=amp):
                logits = model(x)
                loss = loss_fn(logits, y)
        with perf.stage("反向+更新"):
            optimizer.zero_grad(set_to_none=True)
            scaler.scale(loss).backward()  # amp 关闭时 scale() 原样返回 loss
            scaler.step(optimizer)
            scaler.update()
        total_loss += loss.item() * len(y)  # 一批的平均损失 × 张数 = 这一批的总损失
        correct += (logits.argmax(1) == y).sum().item()
        n += len(y)
    return total_loss / n, correct / n


@torch.no_grad()
def evaluate(model, loader, loss_fn, device):
    """验证集 / 测试集上的 (平均损失, 准确率)，不更新参数。"""
    model.eval()
    total_loss, correct, n = 0.0, 0, 0
    for x, y in loader:
        x, y = x.to(device), y.to(device)
        logits = model(x)
        total_loss += loss_fn(logits, y).item() * len(y)
        correct += (logits.argmax(1) == y).sum().item()
        n += len(y)
    return total_loss / n, correct / n


@torch.no_grad()
def predict_all(model, loader, device):
    """跑一遍数据，返回 numpy 数组：(真实标签, 预测标签, 每类概率)。"""
    model.eval()
    ys, probs = [], []
    for x, y in loader:
        probs.append(torch.softmax(model(x.to(device)).float(), dim=1).cpu())
        ys.append(y)
    probs = torch.cat(probs).numpy()
    return torch.cat(ys).numpy(), np.argmax(probs, axis=1), probs

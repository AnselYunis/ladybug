# 文件：src/ladybug/model_io/checkpoint.py
# 作用：模型包 best.pt —— 训练与推理之间唯一的约定。除了权重，还存着推理需要的一切：
#
#   format                       格式版本号，加载时核对（对不上就停，不做"尽力兼容"）
#   model_name / model_options   去模型清单里重建同一个网络
#   plan                         预处理方案：通道、尺寸、均值方差、填充值
#   data                         用的是哪份数据：数据集名、类别表、显示名、配置指纹、快照指纹、各份指纹
#   meta                         来历：哪次训练、第几轮、验证准确率、参数量
#
# 评估、推理都只从这里读：它们不知道 run 目录、不知道训练脚本，也不需要。
# check_same_data 负责"数据对不上就停"：不给不可信的数字。

from pathlib import Path
from typing import Any

import torch

from ladybug.common.paths import RUNS_DIR, rel
from ladybug.data.artifacts import describe
from ladybug.data.snapshot import Snapshot
from ladybug.models import build_model

__all__ = [
    "CKPT_FORMAT",
    "CKPT_NAME",
    "DataMismatch",
    "data_record",
    "save_checkpoint",
    "read_checkpoint",
    "model_from_checkpoint",
    "check_same_data",
    "find_latest_checkpoint",
]

CKPT_FORMAT = 1
CKPT_NAME = "best.pt"


class DataMismatch(RuntimeError):
    """模型包记着的数据和现在的数据不是同一份。"""


def data_record(snap: Snapshot, display_names: dict[str, str], config_fingerprint: str) -> dict[str, Any]:
    """把"这份数据是谁"写进模型包：类别表、快照指纹、各份指纹、配置指纹。"""
    info = describe(snap)
    return {
        "dataset": snap.dataset,
        "classes": list(snap.classes),
        "display_names": dict(display_names),
        "config_fingerprint": config_fingerprint,
        "snapshot": snap.fingerprint,
        "splits": {name: s["fingerprint"] for name, s in info["splits"].items()},
    }


def save_checkpoint(
    path: Path, model, *, model_name: str, model_options: dict, plan: dict, data: dict, meta: dict
) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            "format": CKPT_FORMAT,
            "model_name": model_name,
            "model_options": dict(model_options),
            "plan": dict(plan),
            "data": data,
            "meta": meta,
            "state_dict": {k: v.detach().cpu() for k, v in model.state_dict().items()},
        },
        path,
    )
    return path


def read_checkpoint(path: Path) -> dict:
    """只读内容（还不建网络）。weights_only=True：只读数据，不执行文件里的任何代码。"""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"模型文件不存在: {path}")
    ckpt = torch.load(path, map_location="cpu", weights_only=True)
    if ckpt.get("format") != CKPT_FORMAT:
        raise ValueError(
            f"{rel(path)} 的格式版本是 {ckpt.get('format')!r}，当前只认 {CKPT_FORMAT}：请用当前版本重新训练"
        )
    return {**ckpt, "path": path}


def model_from_checkpoint(ckpt: dict, device: str):
    """按模型名重建网络 → 装上权重 → 评估模式。for_inference=True：不下载预训练权重。"""
    model = build_model(ckpt["model_name"], len(ckpt["data"]["classes"]), for_inference=True, **ckpt["model_options"])
    model.load_state_dict(ckpt["state_dict"])
    return model.to(device).eval()


def check_same_data(ckpt: dict, snap: Snapshot) -> None:
    """训练时的数据 = 现在的数据？不是就停：测试集可能混进了训练用过的图，结果不可信。"""
    then = ckpt["data"]
    if then["classes"] != list(snap.classes):
        raise DataMismatch(f"类别表变了：训练时 {then['classes']}，现在 {list(snap.classes)}")
    if then["snapshot"] != snap.fingerprint:
        raise DataMismatch(
            f"数据变了：训练时快照 {then['snapshot']}，现在 {snap.fingerprint}。"
            f"训练之后重新 prepare 过（换过种子、改过 exclude……）？请用现在的数据重新训练"
        )


def find_latest_checkpoint(dataset: str | None = None) -> Path:
    """最近一次训练的 best.pt。

    给了 dataset 就只在这个数据集的运行目录里找——训练目录名里带数据集，避免拿错另一个数据集的模型。
    """
    pattern = f"*/{CKPT_NAME}" if dataset is None else f"*/{dataset}*/{CKPT_NAME}"
    candidates = sorted((RUNS_DIR / "train").glob(pattern), key=lambda p: p.parent.name)
    if not candidates:
        hint = f"（数据集 {dataset}）" if dataset else ""
        raise FileNotFoundError(f"runs/train/ 下还没有训练好的模型{hint}，请先运行 ladybug train")
    return candidates[-1]

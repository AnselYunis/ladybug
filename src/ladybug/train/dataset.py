# 文件：src/ladybug/train/dataset.py
# 作用：从 prepare 的产物到 DataLoader。
#
#   data = load_training_data(get_dataset("ladybug"))    # 快照 + snapshot.yaml（核对过指纹和配置）
#   loaders = build_loaders(data.snapshot, plan, batch_size=32)
#
# 和卷一的区别：不再读 train.csv；读图走快照（snap.open_image），读到的一定是检查过、登记过的那份字节。

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from torch.utils.data import DataLoader, Dataset

from ladybug.common.yaml_io import load_yaml
from ladybug.data.config_model import DatasetConfig
from ladybug.data.pipeline import load_prepared, processed_dir
from ladybug.data.snapshot import Snapshot
from ladybug.train.transforms import build_transforms, to_model_image

__all__ = ["TrainingData", "load_training_data", "SnapshotDataset", "build_loaders"]

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class TrainingData:
    config: DatasetConfig
    snapshot: Snapshot
    meta: dict[str, Any]  # snapshot.yaml 的内容：各份的指纹、均值方差（normalize）……


def load_training_data(cfg: DatasetConfig, directory: Path | None = None) -> TrainingData:
    directory = directory or processed_dir(cfg.name)
    snap = load_prepared(cfg, directory)  # 产物被改过、配置改过没重跑，都在这里报错
    return TrainingData(cfg, snap, load_yaml(directory / "snapshot.yaml"))


class SnapshotDataset(Dataset):
    """快照里的某一份（train / val / test）。"""

    def __init__(self, snap: Snapshot, split: str, transform, plan: dict):
        part = snap.part(split)
        self.snap, self.transform, self.plan = snap, transform, plan
        self.paths, self.labels = part["path"].tolist(), part["label"].tolist()

    def __len__(self) -> int:
        return len(self.paths)

    def __getitem__(self, i: int):
        image = to_model_image(self.snap.open_image(self.paths[i]), self.plan)  # 读图走快照：先核对再解码
        return self.transform(image), self.labels[i]


def build_loaders(
    snap: Snapshot, plan: dict, batch_size: int, workers: int = 0, device: str = "cpu"
) -> dict[str, DataLoader]:
    """每一份一个 DataLoader。只有 train 打乱、做随机增强；评估时批大一倍（不存梯度，省内存）。"""
    loaders = {}
    for split in snap.splits:
        train = split == "train"
        ds = SnapshotDataset(snap, split, build_transforms(plan, train=train), plan)
        loaders[split] = DataLoader(
            ds,
            batch_size=batch_size if train else batch_size * 2,
            shuffle=train,
            num_workers=workers,
            pin_memory=device == "cuda",
            persistent_workers=workers > 0,
        )
    sizes = " | ".join(f"{s} {len(dl.dataset)} 张" for s, dl in loaders.items())
    logger.info(
        f"DataLoader 就绪：{sizes} | batch {batch_size} | workers {workers} | "
        f"输入 {plan['in_channels']}×{plan['image_size']}² | 归一化 {plan['norm']}"
    )
    return loaders

# 文件：tests/conftest.py
# 作用：测试共用的夹具。规矩：单元测试自己造小图（16×16 / 32×32），不读 data/ 下的真实数据，不需要 GPU。
#       e2e 测试用 tmp_path 里现造的迷你数据集，同样不碰真实数据。

from pathlib import Path

import pandas as pd
import pytest
from PIL import Image

from ladybug.data.snapshot import Snapshot
from ladybug.data.table import standardize


def write_image(path: Path, size: tuple[int, int] = (32, 32), color: tuple[int, int, int] = (10, 20, 30)) -> Path:
    """造一张纯色小图。同一组参数 → 同样的字节 → 同样的内容哈希（测重复检测时就靠这个）。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, color).save(path)
    return path


@pytest.fixture
def species_tree(tmp_path: Path) -> Path:
    """仿造真实数据的组织形式：<物种>/<物种>_<图像类型>/*.jpg（类别在第一级目录）。"""
    root = tmp_path / "Dataset"
    for si, (species, tag) in enumerate((("Coccinella septempunctata", "Closeup"), ("Hippodamia variegata", "Far"))):
        for i in range(4):
            write_image(root / species / f"{species}_{tag}" / f"{species}_{i}.jpg", color=(i * 10 + si, i * 20, 40))
    return root


@pytest.fixture
def snapshot(species_tree: Path):
    """把 species_tree 扫成快照（标准表 + 内容哈希 + 指纹）。"""
    classes = ("Coccinella septempunctata", "Hippodamia variegata")
    rows = [
        (f"{c}/{c}_{tag}/{c}_{i}.jpg", c) for c, tag in ((classes[0], "Closeup"), (classes[1], "Far")) for i in range(4)
    ]
    table = standardize(
        pd.DataFrame(rows, columns=["path", "class_name"]), classes, root=species_tree, source="conftest"
    )
    return Snapshot.create(table, dataset="unit", root=species_tree, classes=classes)

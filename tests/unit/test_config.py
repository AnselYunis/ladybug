# 文件：tests/unit/test_config.py
# 作用：配置读取即校验。写错一个键，启动就报，并且说清是哪个文件、哪个字段、为什么。
#       最后两条用仓库里真实的 configs/datasets.yaml 兜底：YAML 语法、字段名、检查项参数、划分比例
#       任何一处写错，测试就红——这样"配置文件"本身也被测试守着。

from pathlib import Path

import pytest

from ladybug.common.schema import ConfigError
from ladybug.data.config import load_datasets


def write_config(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "datasets.yaml"
    path.write_text(body, encoding="utf-8")
    return path


GOOD = """\
version: 1
datasets:
  demo:
    root: data/raw/Demo
    channels: 3
    classes: [cat, dog]
    layout: {method: class_folders}
    split: {method: stratified, params: {seed: 1, ratios: {train: 0.7, val: 0.15, test: 0.15}}}
    checks:
      before_split: {image_readable: {}, class_known: {}}
      after_split: {split_leakage: {}}
"""


def test_good_config(tmp_path: Path) -> None:
    cfg = load_datasets(write_config(tmp_path, GOOD))["demo"]
    assert cfg.classes == ("cat", "dog")
    assert cfg.channels == 3
    assert cfg.display("cat") == "cat"


def test_unknown_key_is_rejected_with_location(tmp_path: Path) -> None:
    bad = GOOD.replace("    channels: 3", "    channels: 3\n    chanels: 3")  # 少写一个 n
    with pytest.raises(ConfigError, match="chanels"):
        load_datasets(write_config(tmp_path, bad))


def test_unknown_layout_is_rejected(tmp_path: Path) -> None:
    bad = GOOD.replace("method: class_folders", "method: class_folder")
    with pytest.raises(ConfigError, match="layout"):
        load_datasets(write_config(tmp_path, bad))


def test_split_check_in_before_split_is_rejected(tmp_path: Path) -> None:
    bad = GOOD.replace("before_split: {image_readable: {}, class_known: {}}", "before_split: {split_leakage: {}}")
    with pytest.raises(ConfigError, match="after_split"):
        load_datasets(write_config(tmp_path, bad))


def test_ratios_must_sum_to_one(tmp_path: Path) -> None:
    bad = GOOD.replace("test: 0.15", "test: 0.25")
    with pytest.raises(ConfigError, match="ratios"):
        load_datasets(write_config(tmp_path, bad))


def test_exclude_needs_reason(tmp_path: Path) -> None:
    bad = GOOD.replace("    checks:", "    exclude: {cat/1.jpg: TODO}\n    checks:")
    with pytest.raises(ConfigError, match="原因"):
        load_datasets(write_config(tmp_path, bad))


def test_duplicate_class_is_rejected(tmp_path: Path) -> None:
    bad = GOOD.replace("classes: [cat, dog]", "classes: [cat, cat]")
    with pytest.raises(ConfigError, match="重复"):
        load_datasets(write_config(tmp_path, bad))


def test_repository_config_loads() -> None:
    """仓库里那份真实配置必须能读通：字段名、检查项参数、划分比例都在这里过一遍。"""
    datasets = load_datasets()
    assert "ladybug" in datasets
    cfg = datasets["ladybug"]
    assert len(cfg.classes) == 10
    assert cfg.channels == 3
    assert cfg.split.method == "stratified"
    assert set(cfg.checks_before_split) >= {
        "image_readable",
        "class_known",
        "duplicate_content",
        "class_balance",
        "min_short_side",
    }
    assert set(cfg.checks_after_split) == {"split_class_coverage", "split_leakage"}
    assert len(cfg.exclude) == 3  # 审核后剔除的三张重复图

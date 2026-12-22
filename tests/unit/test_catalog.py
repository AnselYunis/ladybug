# 文件：tests/unit/test_catalog.py
# 作用：模型清单（configs/models.yaml）的读取与校验。
#       这里刻意不 import torch：清单是"配置"，读它不该依赖"模型库能不能装"。

from pathlib import Path

import pytest

from ladybug.common.paths import ROOT
from ladybug.common.schema import ConfigError
from ladybug.common.yaml_io import load_yaml
from ladybug.models import catalog as catalog_module
from ladybug.models.catalog import ModelCatalog, model_choice

GOOD = """\
version: 1
families:
  smallcnn:
    module: smallcnn
    enabled: true
    defaults: {in_channels: 3, input_size: 96, norm: dataset, lr: 1e-3, batch_size: 32}
    models:
      smallcnn: {enabled: true, description: "测试用"}
  resnet:
    module: resnet
    enabled: false
    defaults: {in_channels: 3, input_size: 224, norm: imagenet, lr: 1e-4, batch_size: 32}
    models:
      resnet18: {enabled: true, description: "停用的家族里的模型"}
"""


def write_models(tmp_path: Path, body: str) -> Path:
    path = tmp_path / "models.yaml"
    path.write_text(body, encoding="utf-8")
    return path


def test_enabled_and_disabled(tmp_path: Path) -> None:
    cat = ModelCatalog.from_yaml(write_models(tmp_path, GOOD))
    assert cat.names() == ["smallcnn"]
    assert "resnet18" in cat.names(include_disabled=True)
    assert "enabled: false" in (cat.disabled_reason("resnet18") or "")
    info = cat.get("smallcnn")
    assert (info.in_channels, info.input_size, info.norm) == (3, 96, "dataset")


def test_unknown_field_in_defaults_is_rejected(tmp_path: Path) -> None:
    bad = GOOD.replace("norm: dataset", "normm: dataset")
    with pytest.raises(ConfigError, match="normm"):
        ModelCatalog.from_yaml(write_models(tmp_path, bad))


def test_bad_model_name_is_rejected(tmp_path: Path) -> None:
    bad = GOOD.replace("smallcnn: {enabled: true", "Small-CNN: {enabled: true")
    with pytest.raises(ConfigError, match="不合法"):
        ModelCatalog.from_yaml(write_models(tmp_path, bad))


def test_duplicate_model_name_across_families_is_rejected(tmp_path: Path) -> None:
    bad = (
        GOOD
        + """\
  copycat:
    module: resnet
    enabled: true
    defaults: {in_channels: 3, input_size: 224, norm: imagenet, lr: 1e-4, batch_size: 32}
    models:
      smallcnn: {enabled: true, description: "重名"}
"""
    )
    with pytest.raises(ConfigError, match="重复"):
        ModelCatalog.from_yaml(write_models(tmp_path, bad))


def test_repository_catalog_is_consistent() -> None:
    """仓库里的清单：每个家族声明的 module 都必须有对应的 zoo 文件（不 import torch 也能查）。
    这条测试挡的是"清单里登记了一个不存在（或改了名）的模块"。"""
    raw = load_yaml(ROOT / "configs" / "models.yaml")
    zoo = ROOT / "src" / "ladybug" / "models" / "zoo"
    for family, spec in raw["families"].items():
        module = spec["module"].split(".")[-1]
        assert (zoo / f"{module}.py").is_file(), f"家族 {family} 指向 {module}.py，但 zoo/ 里没有这个文件"
    catalog = ModelCatalog.from_yaml(ROOT / "configs" / "models.yaml")
    assert {"smallcnn", "resnet18", "mobilenet_v3_small"} <= set(catalog.names())
    assert catalog.get("smallcnn").norm == "dataset"  # 从零训练：用本数据集的均值方差
    assert catalog.get("resnet18").norm == "imagenet"


def test_model_choice_explains_disabled_model(monkeypatch, tmp_path: Path) -> None:
    """命令行 --model 用停用的模型名：要给出"已停用 + 怎么打开"，而不是 invalid choice。"""
    cat = ModelCatalog.from_yaml(write_models(tmp_path, GOOD))
    monkeypatch.setattr(catalog_module, "default_catalog", lambda: cat)
    assert model_choice("smallcnn") == "smallcnn"
    with pytest.raises(ValueError, match="已停用"):
        model_choice("resnet18")
    with pytest.raises(ValueError, match="没有模型"):
        model_choice("resnet1")

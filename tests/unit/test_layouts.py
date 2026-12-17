# 文件：tests/unit/test_layouts.py
# 作用：组织形式（layout）—— 本数据集靠 class_folders 认类别。"<物种>/<物种>_<类型>/x.jpg"
#       这种两层目录，类别必须取第一级，不能把第二级当成类别。

from pathlib import Path

import pytest

from ladybug.common.registry import RegistryLookupError
from ladybug.data.layouts import LAYOUTS
from tests.conftest import write_image


def test_class_folders_takes_first_level(species_tree: Path) -> None:
    table = LAYOUTS.get("class_folders")(species_tree, extensions=(".jpg",))
    assert set(table["class_name"]) == {"Coccinella septempunctata", "Hippodamia variegata"}
    assert len(table) == 8
    assert all("/" in p for p in table["path"])  # 都是相对路径，用正斜杠
    assert not any("Closeup" in c or "Far" in c for c in table["class_name"])


def test_filename_prefix(tmp_path: Path) -> None:
    for i in range(3):
        write_image(tmp_path / f"cat_{i}.png")
    table = LAYOUTS.get("filename_prefix")(tmp_path, extensions=(".png",))
    assert set(table["class_name"]) == {"cat"}


def test_csv_index(tmp_path: Path) -> None:
    write_image(tmp_path / "a" / "x.png")
    (tmp_path / "meta.csv").write_text("file,species\na/x.png,cat\n", encoding="utf-8")
    table = LAYOUTS.get("csv_index")(tmp_path, file="meta.csv", path_column="file", class_column="species")
    assert table.to_dict("records") == [{"path": "a/x.png", "class_name": "cat"}]


def test_csv_index_reports_missing_columns(tmp_path: Path) -> None:
    (tmp_path / "meta.csv").write_text("file,label\na/x.png,1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="没有列"):
        LAYOUTS.get("csv_index")(tmp_path, file="meta.csv", path_column="file", class_column="species")


def test_unknown_layout_is_rejected() -> None:
    with pytest.raises(RegistryLookupError, match="没有名为"):
        LAYOUTS.get("no_such_layout")

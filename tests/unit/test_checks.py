# 文件：tests/unit/test_checks.py
# 作用：检查项只报告、不处理。这里断言三件事：级别对不对、涉及的样本点得出来、该炸的时候炸。
#       全部用小图（16×16 / 32×32），不读真实数据。

from pathlib import Path

import pandas as pd
import pytest
from PIL import Image

from ladybug.data.checks import CHECKS, CheckSpec, Severity, compile_plan
from ladybug.data.checks.image import image_mode, image_readable, image_size
from ladybug.data.checks.labels import class_balance, class_known, duplicate_content
from ladybug.data.checks.resolution import min_short_side
from ladybug.data.checks.split import split_class_coverage, split_leakage
from ladybug.data.snapshot import Snapshot
from ladybug.data.table import standardize
from tests.conftest import write_image

CLASSES = ("Coccinella septempunctata", "Hippodamia variegata")


def make_snapshot(root: Path, files: dict[str, str]) -> Snapshot:
    """files：{相对路径: 类别名}。类别不在 CLASSES 里的记 label = -1（交给 class_known）。"""
    table = standardize(
        pd.DataFrame(list(files.items()), columns=["path", "class_name"]), CLASSES, root=root, source="unit"
    )
    return Snapshot.create(table, dataset="unit", root=root, classes=CLASSES)


def levels(findings) -> set[str]:
    return {f.severity.label for f in findings}


def test_image_readable_flags_corrupt_file(tmp_path: Path) -> None:
    write_image(tmp_path / "ok.jpg")
    (tmp_path / "bad.jpg").write_bytes(b"not an image at all")
    snap = make_snapshot(tmp_path, {"ok.jpg": CLASSES[0], "bad.jpg": CLASSES[1]})
    found = list(image_readable(snap))
    assert levels(found) == {"错误"}
    assert found[0].paths == ("bad.jpg",)


def test_image_size_and_mode(tmp_path: Path) -> None:
    write_image(tmp_path / "a.jpg", size=(32, 32))
    Image.new("L", (16, 16), 7).save(tmp_path / "gray.jpg")
    snap = make_snapshot(tmp_path, {"a.jpg": CLASSES[0], "gray.jpg": CLASSES[1]})
    assert levels(image_size(snap, width=64, height=64)) == {"警告"}
    assert levels(image_mode(snap, modes=("RGB",))) == {"警告"}


def test_min_short_side_flags_small_images(tmp_path: Path) -> None:
    write_image(tmp_path / "small.jpg", size=(16, 16))
    write_image(tmp_path / "big.jpg", size=(64, 64))
    snap = make_snapshot(tmp_path, {"small.jpg": CLASSES[0], "big.jpg": CLASSES[1]})
    found = list(min_short_side(snap, min_side=32))
    assert "提示" in levels(found) and "警告" in levels(found)
    assert [f for f in found if f.severity == Severity.WARNING][0].paths == ("small.jpg",)


def test_class_known_flags_unknown_class(tmp_path: Path) -> None:
    write_image(tmp_path / "a.jpg")
    snap = make_snapshot(tmp_path, {"a.jpg": "Harmonia axyridis"})  # 不在类别表里
    found = list(class_known(snap))
    assert levels(found) == {"错误"}
    assert "Harmonia axyridis" in found[0].message


def test_class_balance(tmp_path: Path) -> None:
    write_image(tmp_path / "a.jpg")
    write_image(tmp_path / "b.jpg", color=(1, 2, 3))
    snap = make_snapshot(tmp_path, {"a.jpg": CLASSES[0], "b.jpg": CLASSES[1]})
    found = list(class_balance(snap, max_ratio=1.5, min_per_class=3))
    assert levels(found) == {"提示", "错误"}  # 两类都不足 3 张
    assert levels(class_balance(snap, max_ratio=1.5, min_per_class=1)) == {"提示"}


def test_duplicate_content_same_class_is_warning(tmp_path: Path) -> None:
    write_image(tmp_path / "a.jpg")
    write_image(tmp_path / "b.jpg")  # 同色同尺寸 → 同字节
    snap = make_snapshot(tmp_path, {"a.jpg": CLASSES[0], "b.jpg": CLASSES[0]})
    found = list(duplicate_content(snap))
    assert levels(found) == {"警告"}
    assert found[0].paths == ("b.jpg",)  # 路径排序后 b 是副本


def test_duplicate_content_cross_class_is_error(tmp_path: Path) -> None:
    write_image(tmp_path / "a.jpg")
    write_image(tmp_path / "b.jpg")
    snap = make_snapshot(tmp_path, {"a.jpg": CLASSES[0], "b.jpg": CLASSES[1]})
    assert levels(duplicate_content(snap)) == {"错误"}


def test_split_leakage_catches_duplicates_across_splits(tmp_path: Path) -> None:
    write_image(tmp_path / "a.jpg")
    write_image(tmp_path / "b.jpg")
    snap = make_snapshot(tmp_path, {"a.jpg": CLASSES[0], "b.jpg": CLASSES[1]})
    parted = snap.derive(snap.frame.assign(split=["train", "test"]), "手工划分", splits=("train", "test"))
    found = list(split_leakage(parted))
    assert levels(found) == {"错误"}
    assert len(found[0].paths) == 2


def test_split_class_coverage(tmp_path: Path) -> None:
    write_image(tmp_path / "a.jpg")
    snap = make_snapshot(tmp_path, {"a.jpg": CLASSES[0]})
    parted = snap.derive(snap.frame.assign(split=["train"]), "只有一份", splits=("train",))
    assert levels(split_class_coverage(parted, min_per_class=2)) == {"错误"}


def test_compile_plan_checks_names_and_stage() -> None:
    with pytest.raises(Exception, match="没有名为"):
        compile_plan({"no_such_check": CheckSpec()}, "datasets.yaml › checks", after_split=False)
    with pytest.raises(Exception, match="只能写在 after_split"):
        compile_plan({"split_leakage": CheckSpec()}, "datasets.yaml › checks", after_split=False)
    plan = compile_plan(
        {"image_size": CheckSpec(params={"width": 32, "height": 32})}, "datasets.yaml › checks", after_split=False
    )
    assert plan["image_size"].params == {"width": 32, "height": 32}


def test_all_nine_checks_registered() -> None:
    assert set(CHECKS.names()) >= {
        "image_readable",
        "image_size",
        "image_mode",
        "class_known",
        "class_balance",
        "duplicate_content",
        "split_class_coverage",
        "split_leakage",
        "min_short_side",
    }

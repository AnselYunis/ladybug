# 文件：tests/e2e/test_smoke.py
# 作用：一条端到端冒烟测试：prepare → 训练 1 轮 → evaluate → predict。
#
# 它不读 data/ 下的真实数据：在 tmp_path 里现造 3 类 × 6 张 48×48 的小图，用一份临时 datasets.yaml，
# 再把"产物写到哪、运行目录在哪、数据集配置从哪来"三个位置指到 tmp_path。
# 跑完要证明的是链路通、产物在、指纹与数据一致——不是分数，所以只训练 1 轮、只断言结构。

import json
from pathlib import Path

import pytest
from PIL import Image

import ladybug.common.run_dir as run_dir_module
import ladybug.data.pipeline as pipeline_module
import ladybug.evaluate.cli as evaluate_cli
import ladybug.infer.cli as infer_cli
import ladybug.train.cli as train_cli
from ladybug.data.config import load_datasets

CLASSES = ("Calvia quatuordecimguttata", "Coccinella septempunctata", "Hippodamia variegata")

CONFIG = """\
version: 1
datasets:
  smoke:
    root: {root}
    channels: 3
    classes: [{classes}]
    layout: {{method: class_folders}}
    split: {{method: stratified, params: {{seed: 7, ratios: {{train: 0.6, val: 0.2, test: 0.2}}}}}}
    checks:
      before_split: {{image_readable: {{}}, class_known: {{}}, class_balance: {{params: {{max_ratio: 5, min_per_class: 1}}}}}}
      after_split: {{split_class_coverage: {{params: {{min_per_class: 1}}}}, split_leakage: {{}}}}
"""


def make_dataset(root: Path, per_class: int = 10) -> Path:
    # 用 png 而不是 jpg：jpg 有损，颜色只差 1 的两张平涂小图可能被量化成完全相同的字节，
    # 于是 duplicate_content 报"内容重复"、stratified 直接拒绝划分。这是真实的坑，记在这。
    for ci, name in enumerate(CLASSES):
        folder = root / name / f"{name}_Closeup"
        folder.mkdir(parents=True)
        for i in range(per_class):
            Image.new("RGB", (48, 48), (10 + ci * 70, 10 + i * 20, 30 + i * 9 + ci * 5)).save(
                folder / f"{name}_{i}.png"
            )
    return root


@pytest.fixture
def project(tmp_path: Path, monkeypatch) -> dict:
    """迷你项目：自己造数据、自己的配置、自己的产物目录。"""
    raw = make_dataset(tmp_path / "raw" / "Dataset")
    cfg_path = tmp_path / "datasets.yaml"
    cfg_path.write_text(CONFIG.format(root=str(raw).replace("\\", "/"), classes=", ".join(CLASSES)), encoding="utf-8")
    cfg = load_datasets(cfg_path)["smoke"]

    monkeypatch.setattr(pipeline_module, "PROCESSED_DIR", tmp_path / "processed")
    monkeypatch.setattr(run_dir_module, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(run_dir_module, "LOGGING_DIR", tmp_path / "logs")
    for module in (train_cli, evaluate_cli, infer_cli):  # 只改这三个入口看哪份配置
        monkeypatch.setattr(module, "get_dataset", lambda _name, _cfg=cfg: _cfg)
    return {"tmp": tmp_path, "cfg": cfg, "raw": raw}


@pytest.mark.e2e
def test_prepare_train_evaluate_predict(project: dict) -> None:
    tmp, cfg = project["tmp"], project["cfg"]

    # 1) prepare：产物按数据集分目录，快照里每一份都有
    pipeline_module.prepare(cfg)
    out = tmp / "processed" / "smoke"
    assert (out / "index.csv").is_file()
    assert (out / "snapshot.yaml").is_file()
    assert (out / "checks.yaml").is_file()

    # 2) train 1 轮：产物目录独立，模型包在
    assert (
        train_cli.main(
            [
                "--model",
                "smallcnn",
                "--dataset",
                "smoke",
                "--epochs",
                "1",
                "--device",
                "cpu",
                "--workers",
                "0",
                "--batch-size",
                "4",
            ]
        )
        == 0
    )
    ckpts = sorted((tmp / "runs" / "train").glob("*/best.pt"))
    assert ckpts, "训练没有留下 best.pt"
    assert (ckpts[-1].parent / "summary.yaml").is_file()

    # 3) evaluate：先核对快照指纹，再出 JSON + Markdown 报告
    assert evaluate_cli.main(["--ckpt", str(ckpts[-1]), "--split", "val", "--device", "cpu"]) == 0
    evals = sorted((tmp / "runs" / "eval").glob("*/report.json"))
    assert evals, "评估没有留下 report.json"
    report = json.loads(evals[-1].read_text(encoding="utf-8"))
    assert 0.0 <= report["summary"]["val_acc"] <= 1.0
    assert len(report["classes"]) == len(CLASSES)
    assert (evals[-1].parent / "report.md").is_file()

    # 4) predict：单张图出结果，predictions.csv 里有一行
    image = next((tmp / "raw" / "Dataset" / CLASSES[0]).rglob("*.png"))
    assert infer_cli.main(["--ckpt", str(ckpts[-1]), "--source", str(image), "--device", "cpu"]) == 0
    preds = sorted((tmp / "runs" / "predict").glob("*/predictions.csv"))
    assert preds, "预测没有留下 predictions.csv"
    rows = preds[-1].read_text(encoding="utf-8-sig").strip().splitlines()
    assert len(rows) == 2, "单张图应该只有一行结果（外带表头）"
    header, row = rows[0].split(","), rows[1].split(",")
    assert "pred" in header and row[header.index("pred")].strip(), "预测结果里没有类别"

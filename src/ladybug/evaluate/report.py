# 文件：src/ladybug/evaluate/report.py
# 作用：把一次评估的结果写成两份机器/人读的报告：report.json（给程序、给对比表）和 report.md（给人看）。
#
# 报告里必须能回答三个问题：
#   1. 这个数字是在哪份数据上得到的？（数据集、快照指纹、划分指纹）
#   2. 哪个类别差？（每类 precision / recall / F1 + 混淆矩阵）
#   3. 值不值得信？（参数量、推理耗时、测试集只用一次）

import json
from pathlib import Path

import numpy as np
import pandas as pd

__all__ = ["write_json_report", "write_markdown_report", "write_reports"]


def write_json_report(
    path: Path, summary: dict, classes: list[str], per_class: pd.DataFrame, confusion: np.ndarray
) -> Path:
    payload = {
        "summary": summary,
        "classes": list(classes),
        "per_class": json.loads(per_class.to_json(orient="records", force_ascii=False)),
        "confusion": np.asarray(confusion).tolist(),
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def write_markdown_report(
    path: Path, summary: dict, classes: list[str], per_class: pd.DataFrame, confusion: np.ndarray
) -> Path:
    split = summary["split"]
    lines = [
        f"# 评估报告：{summary['model']} @ {summary['dataset']}/{split}",
        "",
        "## 这份数字从哪来",
        "",
        f"- 模型包：`runs/train/{summary['train_run']}/best.pt`（第 {summary['best_epoch']} 轮，"
        f"验证准确率 {summary['val_acc']:.4f}）",
        f"- 数据快照：`{summary['snapshot']}`（准备数据时算的整表指纹，评估前已核对）",
        f"- 划分指纹：`{summary['split_fingerprint']}`（{split} 这一份的内容指纹）",
        f"- 参数量：{summary['n_params']:,}；推理 {summary['images_per_s']:.1f} 张/秒"
        f"（{summary['device']}，含读图和预处理）",
        "",
        "## 总指标",
        "",
        "| 指标 | 值 |",
        "| --- | --- |",
        f"| 准确率 | {summary[f'{split}_acc']:.4f} |",
        f"| 宏 F1（主指标） | {summary[f'{split}_macro_f1']:.4f} |",
        "",
        "## 每类指标",
        "",
        "| 类别 | 精确率 | 召回率 | F1 | 样本数 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for _, r in per_class.iterrows():
        lines.append(
            f"| {r['class']} | {r['precision']:.4f} | {r['recall']:.4f} | {r['f1-score']:.4f} | {int(r['support'])} |"
        )

    lines += ["", "## 混淆矩阵", "", "行 = 真实类别，列 = 预测类别；对角线上是对的。", ""]
    head = "| 真实＼预测 | " + " | ".join(c[:18] for c in classes) + " |"
    lines += [head, "|" + " --- |" * (len(classes) + 1)]
    for name, row in zip(classes, np.asarray(confusion), strict=False):
        lines.append(f"| {name[:18]} | " + " | ".join(str(int(v)) for v in row) + " |")

    worst = per_class.sort_values("recall").iloc[0] if len(per_class) else None
    lines += [
        "",
        "## 怎么读",
        "",
        "- 主指标是宏 F1：10 个类别等权，某一类整体崩掉不会被其他类的高分掩盖。",
        f"- 召回率最低的是 {worst['class']}（{worst['recall']:.4f}），先看混淆矩阵里它被错分成了哪一类。",
        "- 这份报告只在测试集上生成一次：测试集不参与选模型、调超参，否则数字会偏乐观。",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def write_reports(
    out: Path, summary: dict, classes: list[str], per_class: pd.DataFrame, confusion: np.ndarray
) -> tuple[Path, Path]:
    return (
        write_json_report(out / "report.json", summary, classes, per_class, confusion),
        write_markdown_report(out / "report.md", summary, classes, per_class, confusion),
    )

#!/usr/bin/env python
# @File       : metrics.py
# @Path       : ladybug/src/ladybug/evaluate/metrics.py
# @Project    : ladybug
# @Author     : Matri
# @Date       : 2026-12-10 16:37:33
# @Version    : v1.0.0
# @Description:
# @ChangeLog:
#   2026-12-10 16:37:33 | Matri | v1.0.0 | 初始化创建
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.metrics import classification_report, confusion_matrix, f1_score

__all__ = ["Scores", "score", "prediction_table"]


@dataclass(frozen=True)
class Scores:
    accuracy: float
    macro_f1: float
    report: str
    per_class: pd.DataFrame
    confusion: np.ndarray


def score(y_true: np.ndarray, y_pred: np.ndarray, classes: list[str], display: dict[str, str]) -> Scores:
    labels = range(len(classes))
    report = classification_report(y_true, y_pred, labels=labels, target_names=classes, digits=4, zero_division=0)
    table = classification_report(
        y_true, y_pred, labels=labels, target_names=classes, output_dict=True, zero_division=0
    )
    per_class = pd.DataFrame([{"class": c, "name": display.get(c, c), **table[c]} for c in classes])
    return Scores(
        float((y_true == y_pred).mean()),
        float(f1_score(y_true, y_pred, average="macro")),
        report,
        per_class,
        confusion_matrix(y_true, y_pred, labels=labels),
    )


def prediction_table(paths: list[str], y_true, y_pred, probs: np.ndarray, classes: list[str]) -> pd.DataFrame:
    """每张图一行：路径、真实类别、预测类别、预测类别的概率、对没对。"""
    return pd.DataFrame(
        {
            "path": paths,
            "true": [classes[i] for i in y_true],
            "pred": [classes[i] for i in y_pred],
            "prob": probs.max(axis=1).round(4),
            "correct": y_true == y_pred,
        }
    )


if __name__ == "__main__":
    pass

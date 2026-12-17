# -*- coding: utf-8 -*-
# 文件：src/ladybug/data/artifacts.py
# 作用：prepare 的产物怎么写、怎么读。一个数据集一个目录 data/processed/<数据集>/：
#
#   index.csv       最终快照的整张表（含 content_hash、split）
#   snapshot.yaml   指纹、来历（lineage）、各份的指纹和数量、配置指纹、划分参数、均值方差
#   checks.yaml     每一次检查的报告
#   dropped.csv     被剔除的行，原因来自人写的 exclude 清单（没有剔除时不写）
#
# 写：先写到 <目录>.tmp，全部写完再换上去 —— 中途出错，旧产物原样不动，不会留下“半份”。
# 读：重算 index.csv 的指纹，和 snapshot.yaml 记录的比，对不上直接报错。

import shutil
from pathlib import Path
from typing import Any

import pandas as pd

from ladybug.common.paths import rel, resolve_path
from ladybug.common.yaml_io import dump_yaml, load_yaml
from ladybug.data.fingerprint import HASH_COLUMN, fingerprint_of
from ladybug.data.snapshot import Snapshot, SnapshotIntegrityError

__all__ = ["describe", "write_outputs", "read_snapshot"]

_TEXT = {"path": str, "class_name": str, "label": int, HASH_COLUMN: str, "split": str, "source_split": str}


def _counts(snap: Snapshot, frame: pd.DataFrame | None = None) -> dict[str, int]:
    return {name: int(n) for name, n in snap.class_counts(frame).items()}


def describe(snap: Snapshot) -> dict[str, Any]:
    """快照的摘要：写进 snapshot.yaml，也写进运行报告。"""
    info = {"dataset": snap.dataset, "fingerprint": snap.fingerprint, "root": rel(snap.root), "rows": len(snap),
            "classes": list(snap.classes), "class_counts": _counts(snap), "dropped_rows": len(snap.dropped),
            "lineage": [{"fingerprint": fp, "note": note} for fp, note in snap.lineage]}
    if snap.splits:                        # 每一份单独一个指纹：训练时存进模型包，评估时拿来比对
        info["splits"] = {}
        for name in snap.splits:
            part = snap.part(name)
            info["splits"][name] = {"rows": len(part), "fingerprint": fingerprint_of(part, snap.classes),
                                    "class_counts": _counts(snap, part)}
    return info


def write_outputs(out: Path, snap: Snapshot, *, reports: list[dict], extra: dict[str, Any]) -> Path:
    tmp, old = out.with_name(out.name + ".tmp"), out.with_name(out.name + ".old")
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir(parents=True)
    try:
        snap.frame.to_csv(tmp / "index.csv", index=False)
        if not snap.dropped.empty:
            snap.dropped.to_csv(tmp / "dropped.csv", index=False)
        dump_yaml(tmp / "checks.yaml", {"dataset": snap.dataset, "reports": reports},
                  header="检查报告（程序生成）。每份报告的 snapshot 是它检查的那个快照的指纹。")
        dump_yaml(tmp / "snapshot.yaml", {**describe(snap), **extra},
                  header=f"数据集 {snap.dataset} 的快照信息（程序生成，请勿手改）。index.csv 被改过，读回时会报错。")
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)      # 写到一半出错：丢掉半成品，旧产物原样不动
        raise
    if out.exists():
        out.rename(old)
    tmp.rename(out)
    shutil.rmtree(old, ignore_errors=True)
    return out


def read_snapshot(directory: Path) -> tuple[Snapshot, dict[str, Any]]:
    """读回 write_outputs 写出的快照，返回（快照，snapshot.yaml 的内容）。"""
    meta = load_yaml(directory / "snapshot.yaml")
    columns = pd.read_csv(directory / "index.csv", nrows=0).columns
    frame = pd.read_csv(directory / "index.csv", keep_default_na=False,
                        dtype={c: t for c, t in _TEXT.items() if c in columns})
    dropped_csv = directory / "dropped.csv"
    dropped = pd.read_csv(dropped_csv, dtype=str, keep_default_na=False) if dropped_csv.is_file() else None
    steps = [(step["fingerprint"], step["note"]) for step in meta["lineage"]]
    snap = Snapshot(frame, dataset=meta["dataset"], root=resolve_path(meta["root"]), classes=meta["classes"],
                    note=steps[-1][1], history=tuple(steps[:-1]), splits=list(meta.get("splits", {})),
                    dropped=dropped)
    if snap.fingerprint != meta["fingerprint"]:
        raise SnapshotIntegrityError(f"{rel(directory)}/index.csv 的指纹是 {snap.fingerprint}，"
                                     f"snapshot.yaml 记录的是 {meta['fingerprint']}：index.csv 被改过，请重新 prepare")
    return snap, meta

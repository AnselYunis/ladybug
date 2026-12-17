#!/usr/bin/env python
# @File       : recorder.py
# @Path       : ladybug/src/ladybug/common/recorder.py
# @Project    : ladybug
# @Author     : Matri
# @Date       : 2026-12-08 08:41:01
# @Version    : v1.0.0
# @Description:把数字落到文件里面，日志是给人看的，csv / json是给程序的
# @ChangeLog:
#   2026-12-08 08:41:01 | Matri | v1.0.0 | 初始化创建

import csv
import json
from pathlib import Path
from typing import Any


class CSVRecorder:
    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._fields: list[str] | None = None

    def append(self, row: dict[str, Any]) -> None:
        """追加一行，每一次调用时用这一行的键作为表头"""
        new_file = not self.path.exists()
        if self._fields is None:
            self._fields = list(row.keys())

        with self.path.open(mode="a", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=self._fields)
            if new_file:
                writer.writeheader()
            writer.writerow(row)

    def extend(self, rows: list[dict[str, Any]]) -> None:
        """一次追加多行"""
        for row in rows:
            self.append(row)


def save_json(path: Path, data: Any) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return path


def load_json(path: Path) -> Any:
    return json.loads(Path(path).read_text(encoding="utf-8"))


if __name__ == "__main__":
    from ladybug.common.paths import RUNS_DIR

    demo = RUNS_DIR / "_selftest"
    (demo / "demo.csv").unlink(missing_ok=True)  # 先删除上次自检留下的
    rec = CSVRecorder(demo / "demo.csv")
    rec.append({"epoch": 1, "loss": 0.1, "acc": 0.87})
    rec.append({"epoch": 2, "loss": 0.1, "acc": 0.87})
    save_json(demo / "demo.json", {"best_acc": 0.83, "模型": "演示"})
    print((demo / "demo.csv").read_text(encoding="utf-8-sig"))
    print(load_json(demo / "demo.json"))

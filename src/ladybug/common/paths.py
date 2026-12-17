#!/usr/bin/env python
# @File       : paths.py
# @Path       : ladybug/ladybug/common/paths.py
# @Project    : ladybug
# @Author     : Matri
# @Date       : 2026-12-07 15:01:30
# @Version    : v1.0.0
# @Description: 用这个脚本来管理项目当中的所有数据，所有路径唯一的来源
# @ChangeLog:
#   2026-12-07 15:01:30 | Matri | v1.0.0 | 初始化创建
import os
from pathlib import Path

PROJECT_NAME = "ladybug"
ROOT_MARKER = f"{PROJECT_NAME}.workspace"
ROOT_ENV = "LADYBUG_ROOT"


def _search_up(start: Path) -> Path | None:
    start = start.resolve()
    folder = start if start.is_dir() else start.parent
    for candidate in (folder, *folder.parents):
        if (candidate / ROOT_MARKER).is_file():
            return candidate
    return None


def find_root() -> Path:
    """找项目根目录：环境变量 → 从本文件往上 → 从当前目录往上。"""
    env = os.environ.get(ROOT_ENV)
    if env:
        root = Path(env).expanduser().resolve()
        if not (root / ROOT_MARKER).is_file():
            raise FileNotFoundError(f"环境变量 {ROOT_ENV}={env}，但那里没有 {ROOT_MARKER}")
        return root

    for start in (Path(__file__), Path.cwd()):
        root = _search_up(start)
        if root is not None:
            return root

    raise FileNotFoundError(
        f"找不到项目根目录：从 {Path(__file__).resolve().parent} 和当前目录 {Path.cwd()} "
        f"一直往上都没有 {ROOT_MARKER}。\n"
        f"请确认项目根目录里有这个文件，"
        f"或者设置环境变量 {ROOT_ENV} 指向项目根目录。"
    )


ROOT: Path = find_root()

# 配置：configs/models.yaml（模型清单）、configs/datasets.yaml（数据集清单），进 Git
CONFIG_DIR: Path = ROOT / "configs"


def resolve_path(path: str | Path) -> Path:
    """配置里写的路径 → 绝对路径。相对路径一律相对项目根目录（而不是相对“当前在哪个目录运行”）。"""
    path = Path(path).expanduser()
    return path if path.is_absolute() else (ROOT / path).resolve()


# 数据路径（某个数据集具体在哪，写在 configs/datasets.yaml 的 root 里，不在这里写死）
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"  # prepare 的产物：processed/<数据集名>/

# 运行产物
RUNS_DIR: Path = ROOT / "runs"
LOGGING_DIR: Path = ROOT / "logs"


def ensure_dirs() -> None:
    """把运行时需要的目录都创建好"""
    for d in (RAW_DIR, PROCESSED_DIR, RUNS_DIR, LOGGING_DIR):
        d.mkdir(parents=True, exist_ok=True)


def rel(path: Path) -> str:
    try:
        return Path(path).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


if __name__ == "__main__":
    ensure_dirs()
    print("项目根目录 :", ROOT, f"（找到了 {ROOT_MARKER}）")
    print("配置       :", CONFIG_DIR)
    print("原始数据   :", RAW_DIR)
    print("划分结果   :", PROCESSED_DIR)
    print("运行产物   :", RUNS_DIR)
    print("日志       :", LOGGING_DIR)

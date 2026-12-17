# -*- coding: utf-8 -*-
# 文件：src/ladybug/data/cli.py
# 作用：数据模块的命令行（uv run python -m ladybug.data …）。list、checks 在这里；inspect、prepare 在 cli_run.py。
#
#   list                 configs/datasets.yaml 里有哪些数据集
#   checks               已注册的组织形式 / 划分方法 / 检查项，以及它们能配哪些参数
#   inspect <数据集>      扫描 + 划分前检查，不写产物；报告指出的样本给出一段 exclude 草稿，供人审核
#   prepare <数据集>      完整流程，产物写到 data/processed/<数据集>/  [--seed N 覆盖配置里的种子]
#
# 退出码：0 成功；1 数据有问题、需要人审核；2 配置写错了（都只打印原因，不打印调用栈）。

import argparse
import sys

from ladybug.common.paths import rel
from ladybug.common.schema import ConfigError, param_specs
from ladybug.common.text import format_table
from ladybug.data.checks import CHECKS
from ladybug.data.cli_run import cmd_inspect, cmd_prepare
from ladybug.data.config import DEFAULT_PATH, load_datasets
from ladybug.data.layouts import LAYOUTS
from ladybug.data.splitters import SPLITTERS


def _doc(func) -> str:
    return ((func.__doc__ or "").strip().splitlines() or [""])[0]


def cmd_list(_) -> int:
    rows = [[c.name, len(c.classes), c.layout.method, c.split.method,
             rel(c.root) + ("" if c.root.is_dir() else "（不存在）"), c.description]
            for c in load_datasets().values()]
    print(f"{rel(DEFAULT_PATH)}：{len(rows)} 个数据集\n")
    print(format_table(["名字", "类别数", "组织形式", "划分", "root", "说明"], rows, right=[1]))
    return 0


def _params(func) -> str:
    return "；".join(param_specs(func)) or "—"


def cmd_checks(_) -> int:
    for title, registry in (("组织形式（layout.method）", LAYOUTS), ("划分方法（split.method）", SPLITTERS)):
        rows = [[name, _params(registry.get(name)), _doc(registry.get(name))] for name in registry]
        print(f"\n{title}\n" + format_table(["名字", "参数", "说明"], rows))
    rows = [[c.name, "划分后" if c.requires_split else "任意", _params(c.func), c.description]
            for c in map(CHECKS.get, CHECKS)]
    print("\n检查项（checks.before_split / after_split）\n" + format_table(["名字", "阶段", "参数", "说明"], rows))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ladybug data", description="数据集清单、检查与划分")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="列出 configs/datasets.yaml 里的数据集")
    sub.add_parser("checks", help="列出已注册的组织形式、划分方法、检查项")
    sub.add_parser("inspect", help="扫描 + 划分前检查，不写产物").add_argument("dataset")
    p = sub.add_parser("prepare", help="扫描 → 检查 → 划分 → 检查 → 统计 → 写盘")
    p.add_argument("dataset")
    p.add_argument("--seed", type=int, default=None, help="覆盖配置里的随机种子")
    args = parser.parse_args(argv)
    commands = {"list": cmd_list, "checks": cmd_checks, "inspect": cmd_inspect, "prepare": cmd_prepare}
    try:
        return commands[args.command](args)
    except ConfigError as e:                       # 配置写错（YAML 本身写错也算）：一行原因，退出码 2
        print(f"配置错误：{e}", file=sys.stderr)
        return 2

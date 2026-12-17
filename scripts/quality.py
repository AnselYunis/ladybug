#!/usr/bin/env python
# 文件：scripts/quality.py
# 作用：一条命令跑完质量门：ruff check（规则）→ ruff format --check（格式）→ pytest（测试）。
#       三条都过才返回 0；任何一条不过就返回它的退出码，并把"哪一步红了"打在最后一行。
#
#   uv run python scripts/quality.py           全部
#   uv run python scripts/quality.py --fast    跳过 e2e（只跑单元测试，几秒钟）
#
# 为什么不在 pyproject 里定义脚本：那是打包工具的字段，各家用得不一样；
# 一个 30 行的脚本谁都能读，也方便把门槛调紧（比如加 --cov）。

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# 只查这些目录：data / runs / logs 里是数据与产物，扫它们既慢又没意义
TARGETS = ["src", "tests", "scripts"]


def run(name: str, cmd: list[str]) -> int:
    print(f"\n=== {name} ===", flush=True)
    print("$ " + " ".join(cmd), flush=True)
    return subprocess.call(cmd, cwd=ROOT)


def main(argv: list[str]) -> int:
    fast = "--fast" in argv
    pytest_cmd = [sys.executable, "-m", "pytest", "-q"]
    if fast:
        pytest_cmd += ["-m", "not e2e"]
    steps = [
        # --no-cache：不往仓库里写 .ruff_cache（CI 上只读检出、或缓存目录权限不对时也不会失败）
        ("ruff check", [sys.executable, "-m", "ruff", "check", "--no-cache", *TARGETS]),
        ("ruff format --check", [sys.executable, "-m", "ruff", "format", "--check", "--no-cache", *TARGETS]),
        ("pytest", pytest_cmd),
    ]
    for name, cmd in steps:
        code = run(name, cmd)
        if code != 0:
            print(f"\n质量门：{name} 没过（退出码 {code}）", flush=True)
            return code
    print("\n质量门：全绿", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

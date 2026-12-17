# 文件：src/ladybug/infer/__main__.py
# 作用：让 uv run python -m ladybug.infer … 能运行。命令在 cli.py。
import sys

from ladybug.infer.cli import main

sys.exit(main())

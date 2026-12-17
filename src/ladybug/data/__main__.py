# -*- coding: utf-8 -*-
# 文件：src/ladybug/data/__main__.py
# 作用：让 uv run python -m ladybug.data … 能运行。命令都在 cli.py。
import sys

from ladybug.data.cli import main

sys.exit(main())

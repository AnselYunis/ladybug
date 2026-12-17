# 文件：tests/unit/test_cli.py
# 作用：统一入口的路由与退出码。这几条不 import torch，所以即使没装模型库也能跑——
#       入口层本来就只做分发，不该把整个项目拖进 import。

from ladybug.cli import COMMANDS, main


def test_help_lists_all_commands(capsys) -> None:
    assert main([]) == 0
    out = capsys.readouterr().out
    for name in ("prepare", "train", "evaluate", "predict"):
        assert name in out


def test_unknown_command_is_rejected(capsys) -> None:
    assert main(["trainn"]) == 2
    assert "没有这个命令" in capsys.readouterr().err


def test_version(capsys) -> None:
    assert main(["--version"]) == 0
    assert "ladybug" in capsys.readouterr().out


def test_all_documented_commands_are_wired() -> None:
    assert set(COMMANDS) == {"prepare", "train", "evaluate", "compare", "predict", "data", "models"}

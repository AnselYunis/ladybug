# 文件：src/ladybug/common/text.py
# 作用：终端里的文字表格。汉字在屏幕上占 2 格，str.ljust 却按 1 格算，中文表格会歪。
#       perf.py 的耗时表、models / data 命令行的各种列表都用这里的函数，不再各写一份。

import unicodedata
from collections.abc import Iterable, Sequence


def display_width(text: str) -> int:
    """字符串在屏幕上占几格：汉字等全角字符占 2 格，其余占 1 格。

    >>> display_width("hello")
    5
    >>> display_width("你好")
    4
    >>> display_width("hi你好")
    6
    """
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in text)


def ljust(text: str, width: int) -> str:
    """按屏幕宽度左对齐。

    >>> ljust("你好", 6)
    '你好  '
    """
    return text + " " * max(width - display_width(text), 0)


def rjust(text: str, width: int) -> str:
    """按屏幕宽度右对齐（数字列用）。

    >>> rjust("42", 4)
    '  42'
    """
    return " " * max(width - display_width(text), 0) + text


def format_table(
    header: Sequence[str],
    rows: Iterable[Sequence[object]],
    right: Iterable[int] = (),
    indent: int = 2,
    gap: int = 2,
    widths: Sequence[int] | None = None,
) -> str:
    """把二维数据排成对齐的文字表。

    right：哪几列右对齐（填列号，从 0 开始），一般是数字列。
    widths：每列的显示宽度；不传就自动取该列最宽的一格。
    最后一列不补空格，避免行尾拖一串空白。

    >>> print(format_table(["名字", "数量"], [["vgg16", 138357544], ["lenet5", 61706]], right=[1]))
      名字         数量
      vgg16   138357544
      lenet5      61706
    """
    table = [[str(c) for c in header]] + [[str(c) for c in row] for row in rows]
    n = len(header)
    if widths is None:
        widths = [max(display_width(row[i]) for row in table) for i in range(n)]
    else:
        widths = list(widths)
        if len(widths) != n:
            raise ValueError(f"widths 长度应为 {n}（等于列数），收到 {len(widths)}")
    right = set(right)
    lines = []
    for row in table:
        cells = []
        for i, cell in enumerate(row):
            last = i == n - 1
            if i in right:
                cells.append(rjust(cell, widths[i]))
            else:
                cells.append(cell if last else ljust(cell, widths[i]))
        lines.append((" " * indent + (" " * gap).join(cells)).rstrip())
    return "\n".join(lines)


def format_table_separator(widths: Sequence[int], gap: int = 2, char: str = "-", indent: int = 2) -> str:
    """生成与 format_table 列宽匹配的分隔线（表头和数据之间的横线）。

    注意：format_table 的最后一列不补空格，这里按“每列都补满”算总宽，
    所以分隔线通常比真实表格略长，正好压在表头下面当横线用。

    >>> format_table_separator([3, 4], gap=1, indent=0)
    '--------'
    """
    return " " * indent + char * (sum(widths) + gap * (len(widths) - 1))


if __name__ == "__main__":
    print(
        format_table(
            ["名字", "数量", "说明"],
            [["vgg16", 138_357_544, "VGG-16（2014）"], ["lenet5", 61_706, "最早的卷积网络"]],
            right=[1],
        )
    )
    print()
    # 显式列宽 + 分隔线的用法（models 列表就是这一套）
    header = ["名字", "参数量", "说明"]
    widths = [12, 12, 0]
    print(
        format_table(
            header,
            [["vgg16", "138,357,544", "VGG-16（2014）"], ["lenet5", "61,706", "最早的卷积网络"]],
            right=[1],
            widths=widths,
        )
    )
    print(format_table_separator(widths))

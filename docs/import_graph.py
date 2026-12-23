"""生成一张"分层依赖图"（PNG）和一份 mermaid + 明细表（Markdown）。

设计取舍：箭头只画"相邻层"的依赖，跨层依赖写进框里（`uses:` 一行）。
这样图不会变成一团交叉线，而信息一条不少。

用法（在项目根目录）：uv run python docs/import_graph.py
"""

import ast
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

SRC = Path("src/ladybug")
OUT_MD = Path("docs/import-graph.md")
OUT_PNG = Path("docs/import-graph.png")

# 层号越大越靠上（上层依赖下层）
LAYERS = [
    ["cli"],
    ["evaluate", "infer"],
    ["train"],
    ["model_io"],
    ["models"],
    ["data"],
    ["common", "frame_source"],
]
PKGS = [p for layer in LAYERS for p in layer]
COLOR = {"common": "#e3ebf7", "frame_source": "#f0f0f0", "data": "#dcebd9", "models": "#fdf1d4",
         "model_io": "#f8dde4", "train": "#dbe7f7", "evaluate": "#e7ddf6", "infer": "#d9f0f2",
         "cli": "#ececec"}


def pkg_of(module: str) -> str | None:
    parts = module.split(".")
    if parts[0] != "ladybug":
        return None
    return parts[1] if len(parts) > 1 and parts[1] in PKGS else "cli"


edges: Counter = Counter()
file_edges: dict[str, Counter] = defaultdict(Counter)
stats: dict[str, list[int]] = {}
for path in sorted(SRC.rglob("*.py")):
    if "__pycache__" in str(path):
        continue
    mod = "ladybug." + str(path.relative_to(SRC).with_suffix("")).replace("\\", ".").replace("/", ".")
    src = pkg_of(mod)
    text = path.read_text(encoding="utf-8")
    stats.setdefault(src, [0, 0])
    stats[src][0] += 1
    stats[src][1] += len(text.splitlines())
    for node in ast.walk(ast.parse(text)):
        targets = []
        if isinstance(node, ast.ImportFrom) and node.module:
            targets.append(node.module)
            targets += [f"{node.module}.{a.name}" for a in node.names]
        elif isinstance(node, ast.Import):
            targets += [a.name for a in node.names]
        for t in targets:
            dst = pkg_of(t)
            if dst and dst != src:
                edges[(src, dst)] += 1
                file_edges[str(path.relative_to(SRC)).replace("\\", "/")][dst] += 1

layer_of = {name: len(LAYERS) - 1 - i for i, layer in enumerate(LAYERS) for name in layer}
deps = defaultdict(set)
for a, b in edges:
    deps[a].add(b)

# ---------------------------------------------------------------- PNG
fig, ax = plt.subplots(figsize=(13.2, 9.0))
ax.set_xlim(0, 14)
ax.set_ylim(-0.9, len(LAYERS) + 0.45)
ax.axis("off")
W, H = 3.1, 0.78
box: dict[str, tuple[float, float]] = {}


def text_of(name: str) -> str:
    n_files, n_lines = stats.get(name, [0, 0])
    used = sorted(deps[name])
    if len(used) <= 3:
        uses = ["uses: " + (" › ".join(used) or "—")]
    else:  # 依赖多就折成两行，别撑出框外
        uses = ["uses: " + " › ".join(used[:3]), "      " + " › ".join(used[3:])]
    return "\n".join([name, f"{n_files} files · {n_lines} lines", *uses])


for layer_index, layer in enumerate(LAYERS):
    y = len(LAYERS) - 1 - layer_index          # cli 在最上面
    spacing = 14 / (len(layer) + 1)
    for i, name in enumerate(layer):
        x = spacing * (i + 1)
        box[name] = (x, y)
        ax.add_patch(FancyBboxPatch((x - W / 2, y - H / 2), W, H, boxstyle="round,pad=0.05",
                                    facecolor=COLOR[name], edgecolor="#5a5a5a", linewidth=1.2, zorder=3))
        ax.text(x, y, text_of(name), ha="center", va="center", fontsize=7.8, zorder=4, linespacing=1.55)

# 只画相邻层的箭头（|层差| == 1），其余依赖已经写在框的 uses 里
for (a, b), n in edges.items():
    if abs(layer_of[a] - layer_of[b]) != 1:
        continue
    (x1, y1), (x2, y2) = box[a], box[b]
    upper, lower = (a, b) if layer_of[a] > layer_of[b] else (b, a)
    (xu, yu), (xl, yl) = box[upper], box[lower]
    ax.add_patch(FancyArrowPatch((xu, yu - H / 2), (xl, yl + H / 2), arrowstyle="-|>", mutation_scale=15,
                                 linewidth=1.0 + min(n, 20) / 12, color="#1f4e79", zorder=2,
                                 shrinkA=3, shrinkB=5))
    ax.text((xu + xl) / 2 + 0.16, (yu + yl) / 2, f"{upper} → {lower}  ({n})", fontsize=7.4,
            color="#1f4e79", va="center", zorder=5,
            bbox={"boxstyle": "round,pad=0.18", "facecolor": "white", "edgecolor": "none", "alpha": 0.9})

ax.text(0.2, len(LAYERS) + 0.18, "ladybug — layer map (arrow = import; only neighbouring layers drawn)",
        fontsize=13, fontweight="bold")
ax.text(0.2, -0.75, "Cross-layer dependencies are written inside each box (`uses:`). "
                    "Line width grows with the number of imports.",
        fontsize=8.6, color="#444")
fig.tight_layout()
fig.savefig(OUT_PNG, dpi=150, bbox_inches="tight")
plt.close(fig)

# ---------------------------------------------------------------- Markdown
md = [
    "# import 依赖图（程序生成，别手改）",
    "",
    "![依赖图](import-graph.png)",
    "",
    "- 图：`docs/import-graph.png` ｜ 生成脚本：`docs/import_graph.py`（解析 `src/ladybug/**/*.py` 的 import）",
    "- 读法：**框里 `uses:` 是它直接 import 的包**；箭头只画相邻层的，线越粗 import 越多",
    "",
    "## 每个包依赖谁（去重）",
    "",
    "| 包 | 文件数 | 行数 | 依赖 |",
    "| --- | ---: | ---: | --- |",
]
for name in ["cli", "evaluate", "infer", "train", "model_io", "models", "data", "common", "frame_source"]:
    n_files, n_lines = stats.get(name, [0, 0])
    md.append(f"| `{name}` | {n_files} | {n_lines} | {', '.join(f'`{x}`' for x in sorted(deps[name])) or '**无**'} |")

md += ["", "## 包级依赖矩阵（行 import 列，数字 = 次数）", ""]
order = ["cli", "evaluate", "infer", "train", "model_io", "models", "data", "common", "frame_source"]
header = "| from \\ to | " + " | ".join(f"`{c}`" for c in order) + " |"
md += [header, "| --- |" + " ---: |" * len(order)]
for r in order:
    cells = [f"**{edges[(r, c)]}**" if edges[(r, c)] else "" for c in order]
    md.append(f"| `{r}` | " + " | ".join(cells) + " |")

md += ["", "## 跨包的文件级明细", "", "| 文件 | import 了别的包的什么（次数） |", "| --- | --- |"]
for f, counter in sorted(file_edges.items()):
    md.append(f"| `{f}` | {', '.join(f'{k}×{v}' for k, v in sorted(counter.items()))} |")

md += [
    "",
    "## 从图里要看出来的三件事",
    "",
    "1. `common` 和 `frame_source` **没有任何项目内依赖**（`uses: —`）：它们在底层，谁都能用它们，它们不知道上面有谁。",
    "2. `evaluate`（14 次）和 `infer`（8 次）**都 import 了 `train`**：刻意的复用，见 `docs/adr/0003`，不是画错了。",
    "3. `cli` 是**唯一** import 了全部阶段包的模块，且都是函数体内 import——启动快，`ladybug --help` 不会拉起 torch。",
    "",
]
OUT_MD.write_text("\n".join(md), encoding="utf-8")
print(f"{OUT_MD}  {len(md)} 行")
print(f"{OUT_PNG}  {OUT_PNG.stat().st_size / 1024:.0f} KB")

# 文件：src/ladybug/evaluate/compare.py
# 作用：把 runs/eval/ 下的最终评估汇总成一张对比表（compare.csv + compare.md），并写出结论。
#       它不碰模型、不碰数据，输入只有每次评估留下的 summary.yaml。
#       只有同一份数据（同一个快照）上的结果才放在一起比，混了不同快照会明确提醒。
#
#   uv run ladybug compare

import sys

import pandas as pd

from ladybug.common.paths import RUNS_DIR, rel
from ladybug.common.run_dir import start_run
from ladybug.common.yaml_io import load_yaml

__all__ = ["main", "build_table", "conclusion"]

COLUMNS = ["model", "n_params", "test_acc", "test_macro_f1", "images_per_s", "best_epoch", "snapshot", "train_run"]


def build_table() -> pd.DataFrame:
    rows = [load_yaml(p) for p in sorted((RUNS_DIR / "eval").glob("*/summary.yaml"))]
    rows = [r for r in rows if r.get("split") == "test"]  # 只有最终评估才进对比表
    if not rows:
        return pd.DataFrame(columns=COLUMNS)
    df = pd.DataFrame(rows).drop_duplicates(subset="train_run", keep="last")  # 同一次训练评估多遍：留最新的
    return df[COLUMNS].sort_values("test_macro_f1", ascending=False).reset_index(drop=True)


def conclusion(df: pd.DataFrame) -> list[str]:
    """人话结论：谁最好、好在哪、代价是什么。没有数据时给一句明确的"还没有结果"。"""
    if df.empty:
        return ["还没有测试集上的最终评估，先跑 `uv run ladybug evaluate --final`。"]
    best, worst = df.iloc[0], df.iloc[-1]
    lines = [
        f"宏 F1 最高的是 {best['model']}（{best['test_macro_f1']:.4f}，准确率 {best['test_acc']:.4f}，"
        f"参数量 {int(best['n_params']):,}，{best['images_per_s']:.1f} 张/秒）。",
        f"最低的是 {worst['model']}（{worst['test_macro_f1']:.4f}），两者差 "
        f"{best['test_macro_f1'] - worst['test_macro_f1']:.4f}。",
    ]
    fastest = df.loc[df["images_per_s"].idxmax()]
    smallest = df.loc[df["n_params"].idxmin()]
    lines.append(
        f"最快的是 {fastest['model']}（{fastest['images_per_s']:.1f} 张/秒），"
        f"最小的是 {smallest['model']}（{int(smallest['n_params']):,} 参数）。"
    )
    if best["model"] != fastest["model"]:
        gap = best["test_macro_f1"] - fastest["test_macro_f1"]
        lines.append(
            f"{fastest['model']} 比 {best['model']} 快 "
            f"{fastest['images_per_s'] / max(best['images_per_s'], 0.1):.1f} 倍，"
            f"宏 F1 {'少' if gap >= 0 else '反而多'} {abs(gap):.4f}："
            f"要不要用它，取决于部署端能不能等 {1 / max(best['images_per_s'], 0.1):.2f} 秒一张。"
        )
    if df["snapshot"].nunique() > 1:
        lines.append(f"注意：这些结果来自 {df['snapshot'].nunique()} 个不同的数据快照，不同快照之间不能直接比。")
    return lines


def main(argv: list[str] | None = None) -> int:
    run, logger = start_run("compare")
    df = build_table()
    if df.empty:
        logger.warning("runs/eval/ 下还没有测试集上的最终评估，请先运行：uv run ladybug evaluate --final")
        return 1
    df.to_csv(run.file("compare.csv"), index=False, encoding="utf-8-sig")
    lines = conclusion(df)
    md = [
        "# 模型对比（同一数据快照）",
        "",
        "| 模型 | 参数量 | 准确率 | 宏 F1 | 张/秒 | 最好轮次 |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    md += [
        f"| {r['model']} | {int(r['n_params']):,} | {r['test_acc']:.4f} | {r['test_macro_f1']:.4f} | "
        f"{r['images_per_s']:.1f} | {int(r['best_epoch'])} |"
        for _, r in df.iterrows()
    ]
    md += ["", "## 结论", ""] + [f"- {line}" for line in lines] + [""]
    run.file("compare.md").write_text("\n".join(md), encoding="utf-8")
    logger.info(f"共 {len(df)} 个模型：\n{df.to_string(index=False)}")
    for line in lines:
        logger.info(line)
    logger.info(f"对比表：{rel(run.file('compare.md'))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

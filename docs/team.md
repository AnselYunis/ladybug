# 分工表（team.md）

- 组名：（待填）
- 方向：生物与生活 · 昆虫图像分类
- 数据集：Ladybird Image Dataset（10 类，2500 张，CC0）
- 组长：任建宇

## 一、模块负责人

每人至少 1 个基础模块 + 1 个扩展项。本组**扩展项暂不认领**（先做基础线），
所以"扩展项"一栏先留空，后续认领时再填，并同步到提交记录。

| 成员 | 学号 | 负责的基础模块（M1–M9） | 负责的代码 | 扩展项 | Git 分支 |
| --- | --- | --- | --- | --- | --- |
| 任建宇（组长） | （待填） | M1 问题定义与架构设计、M2 仓库骨架与分层、M3 配置与校验 | `docs/design.md`、`docs/architecture.md`、`docs/adr/*`、`src/ladybug/common/*`、`src/ladybug/cli.py`、`pyproject.toml` | 暂不认领 | `feat/repo-skeleton` |
| 组员 2（待填） | （待填） | M4 数据流水线 | `src/ladybug/data/{layouts,checks,splitters,snapshot,artifacts,pipeline,stats}/*`、`configs/datasets.yaml` | 暂不认领 | `feat/data-pipeline` |
| 组员 3（待填） | （待填） | M5 模型清单与训练 | `src/ladybug/models/*`、`src/ladybug/models/zoo/*`、`src/ladybug/train/*`、`configs/models.yaml` | 暂不认领 | `feat/models-train` |
| 组员 4（待填） | （待填） | M6 模型包与评估、M7 推理入口 | `src/ladybug/model_io/*`、`src/ladybug/evaluate/*`、`src/ladybug/infer/*` | 暂不认领 | `feat/eval-infer` |
| 全体 | — | M8 测试与质量门、M9 团队协作 | `tests/*`、`scripts/quality.py`、`CONTRIBUTING.md`、本文件 | — | 各自的 PR |

> 3–5 人组：上面按 4 人排。只有 3 人时，把"组员 4"的 M7 并入"组员 3"，M6 留给组长；
> 有 5 人时，把 M4 拆成"数据接入（layouts/splitters）"与"检查与产物（checks/snapshot/artifacts）"两块。

## 二、每人要能讲清的三件事（答辩会抽人问）

1. 我负责的模块**在哪一层**、**依赖谁**、**谁依赖它**（`docs/architecture.md` 第 1 节）。
2. 我负责的模块**改一处要动哪些文件**，为什么这个成本是可接受的（`architecture.md` 第 3 节的表）。
3. 我负责的部分，**哪个决定做过取舍**，代价是什么（`docs/adr/`）。

## 三、协作约定

- 分支：`main` 只接受 PR；功能分支命名 `<type>/<模块>`，如 `feat/data-pipeline`。
- 合并请求：每个基础模块至少一次组内评审，评审意见写在 PR 里（不能只有 "LGTM"）。
- 提交信息：`<type>(<范围>): <做了什么>`，例如 `feat(models): 新增 smallcnn 家族`。
- 谁的模块谁审：改到别人负责的文件，必须在 PR 里 @ 对方。
- 代码可以借 AI 写，但**每个模块的负责人必须能讲清每一行为什么这么写**；讲不清的项，答辩时不得分。

## 四、评审记录（每完成一个模块补一行）

| 日期 | 模块 | PR | 评审人 | 主要意见 |
| --- | --- | --- | --- | --- |
| （待填） | M2 仓库骨架 | （待填） | （待填） | （待填） |

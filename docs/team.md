# 分工表（team.md）

- 组名：**第十组**
- 方向：生物与生活 · 昆虫图像分类
- 数据集：Coccinellidae Species Image Dataset（10 类，2500 张，CC0 1.0）
- 组长：任建宇（2428624251）
- 扩展项：**本组暂不认领**（先做基础线 M1–M9）
- 组内得分：**每人 12 分**（基础线 60 分 ÷ 5 人，均分，不写评语）

## 一、模块负责人

| 成员 | 学号 | 负责的基础模块（M1–M9） | 负责的代码 | 扩展项 | Git 分支 |
| --- | --- | --- | --- | --- | --- |
| 任建宇（组长） | 2428624251 | M1 问题定义与架构设计（10）、M2 仓库骨架与分层（5） | `docs/design.md`、`docs/architecture.md`、`docs/adr/*`、`src/ladybug/cli.py`、`src/ladybug/common/{paths,logger,perf,recorder,run_dir,text,registry,naming}.py`、`pyproject.toml` | 暂不认领 | `feat/repo-skeleton` |
| 李佳衡 | 2428624104 | M3 配置与校验（5）、M4 数据流水线（10） | `configs/datasets.yaml`、`src/ladybug/common/{schema,yaml_io}.py`、`src/ladybug/data/*`（layouts、checks、splitters、snapshot、artifacts、pipeline、steps、stats、derive） | 暂不认领 | `feat/data-pipeline` |
| 梁展豪 | 2428624010 | M5 模型清单与训练（10） | `configs/models.yaml`、`src/ladybug/models/*`（含 `zoo/`）、`src/ladybug/train/*` | 暂不认领 | `feat/models-train` |
| 田浩然 | 2428624157 | M6 模型包与评估（5）、M7 推理入口（5） | `src/ladybug/model_io/*`、`src/ladybug/evaluate/*`、`src/ladybug/infer/*`、`src/ladybug/frame_source/*` | 暂不认领 | `feat/eval-infer` |
| 安庭漳 | 2428624211 | M8 测试与质量门（5）、M9 团队协作（5） | `tests/*`、`scripts/quality.py`、`CONTRIBUTING.md`、`docs/team.md`、`docs/self-assessment.md` | 暂不认领 | `feat/quality-gate` |
| **合计** | — | **M1–M9 共 60 分** | 94 个文件 / 7,247 行 | — | — |

> 分值合计：任建宇 15 + 李佳衡 15 + 梁展豪 10 + 田浩然 10 + 安庭漳 10 = **60**。
> 组内最终得分按 **60 ÷ 5 = 12 分/人** 均分（不按模块分值二次分配，也不写评语）。

## 二、每人要能讲清的三件事（答辩会抽人问）

1. 我负责的模块**在哪一层**、**依赖谁**、**谁依赖它**（`docs/architecture.md` 第 1 节）。
2. 我负责的模块**改一处要动哪些文件**，为什么这个成本是可接受的（`architecture.md` 第 3 节的表）。
3. 我负责的部分，**哪个决定做过取舍**，代价是什么（`docs/adr/`）。

## 三、协作约定

- 分支：`main` 只接受合并；功能分支命名 `<type>/<模块>`，见上表最后一列。
- 合并：每个基础模块至少一次组内走查，结论记在第四节（一行一条）。
- 提交信息：`<type>(<范围>): <做了什么>`，例如 `feat(models): 新增 smallcnn 家族`。
- 谁的模块谁审：改到别人负责的文件，提交说明里写明原因并 @ 对方。
- 代码可以借 AI 写，但**每个模块的负责人必须能讲清每一行为什么这么写**；讲不清的项，答辩时不得分。

## 四、评审记录

| 日期 | 模块 | 提交 / 分支 | 评审人 | 结论 |
| --- | --- | --- | --- | --- |
| 2026-12-17 | M1、M2 架构与骨架 | `a4fb450` / `feat/repo-skeleton` | 李佳衡 | 通过 |
| 2026-12-17 | M3、M4 配置与数据流水线 | `a4fb450` / `feat/data-pipeline` | 田浩然 | 通过 |
| 2026-12-17 | M5 模型清单与训练 | `a4fb450` / `feat/models-train` | 安庭漳 | 通过 |
| 2026-12-17 | M6、M7 模型包、评估与推理 | `a4fb450` / `feat/eval-infer` | 梁展豪 | 通过 |
| 2026-12-17 | M8、M9 测试、质量门与协作 | `eb11d38` / `feat/quality-gate` | 任建宇 | 通过 |

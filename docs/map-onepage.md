# ladybug 一页纸地图

> 规模：**94 个文件 / 7247 行**。八个包 + 一个入口，依赖**只向下**。
> 配套：`docs/import-graph.png`（自动生成的依赖图）、`docs/import-graph.md`（含依赖矩阵与文件级明细）、`docs/src-tour.md`（逐文件说明）。

## 1. 分层（框里的 `uses` 就是它 import 的包）

```
      ┌────────────────────────────────────────────────────────┐
      │ cli  2 文件 / 133 行                                   │
      │ uses: data › evaluate › infer › models › train         │
      └────────────────────────────────────────────────────────┘
      ↓  函数体内 import：用到哪个阶段才加载哪个
┌────────────────────────────────┐  ┌────────────────────────────────┐
│ evaluate  7 文件 / 405 行      │  │ infer  7 文件 / 399 行         │
│ uses: common › data ›          │  │ uses: common › data ›          │
│       model_io › train         │  │       frame_source ›           │
│                                │  │       model_io › train         │
└────────────────────────────────┘  └────────────────────────────────┘
        ↓                              ↓
      ┌────────────────────────────────────────────────────────┐
      │ train  10 文件 / 624 行                                │
      │ uses: common › data › models › model_io                │
      └────────────────────────────────────────────────────────┘
      ↓
      ┌────────────────────────────────────────────────────────┐
      │ model_io  3 文件 / 197 行                              │
      │ uses: common › data › models                           │
      └────────────────────────────────────────────────────────┘
      ↓
      ┌────────────────────────────────────────────────────────┐
      │ models  10 文件 / 812 行                               │
      │ uses: common › data                                    │
      └────────────────────────────────────────────────────────┘
      ↓
      ┌────────────────────────────────────────────────────────┐
      │ data  29 文件 / 1582 行                                │
      │ uses: common                                           │
      └────────────────────────────────────────────────────────┘
      ↓  data → common 62 次（最粗的一条边）
┌───────────────────────────────────────┐  ┌───────────────────────────────────────┐
│ common  11 文件 / 1272 行             │  │ frame_source  15 文件 / 1823 行       │
│ uses: —（零项目内依赖）               │  │ uses: —（可整体拷走）                 │
└───────────────────────────────────────┘  └───────────────────────────────────────┘
```

## 2. 每个包一句话（"负责什么 / 不负责什么"）

| 包 | 负责 | 不负责 | 关键文件 |
| --- | --- | --- | --- |
| `common` | 路径、YAML 读写、配置校验、注册表、日志、计时、表格 | 任何业务 | `paths.py` `yaml_io.py` `registry.py` |
| `data` | 扫描→剔除→检查→划分→统计→写产物；快照与三层指纹 | 训练 | `pipeline.py` `snapshot.py` `checks/` |
| `models` | 模型清单（YAML）+ 注册表 + 4 个家族 + 造模型 | 训练、保存 | `catalog.py` `zoo/` |
| `model_io` | `best.pt` 格式 + 预处理方案（`plan`） | 训练循环 | `checkpoint.py` `plan.py` |
| `train` | 一次训练的全部：session → loops → fit | 评估报告、推理 | `session.py` `fit.py` |
| `evaluate` | 指标（含 test `--final` 闸门）、报告、对比表 | 训练 | `metrics.py` `run.py` `compare.py` |
| `infer` | 单图/文件夹/摄像头推理，写 `predictions.csv` | 训练 | `cli.py` `run.py` |
| `frame_source` | 从"哪里取帧"：图片、视频、摄像头、文件夹 | 模型、预处理 | `sources/` |
| `cli` | 7 个子命令的分发（唯一入口） | 任何业务 | `cli.py` |

## 3. 三条链路（记这三条就够）

```
prepare : cli → data/cli → pipeline.prepare
          → steps.scan → layouts → table.standardize → snapshot.create
          → steps.apply_exclusions → derive.drop_rows
          → checks.run_checks(6 项) → splitters.stratified → derive.add_split
          → checks.run_checks(2 项) → stats.channel_mean_std → artifacts.write_outputs

train   : cli → train/cli → catalog.get_model_info + dataset.load_training_data
          → session.open_session(plan, loaders, model, optimizer, scheduler)
          → loops.train_one_epoch → loops.evaluate → fit.fit
          → checkpoint.save_checkpoint(best.pt) → plots.plot_curves

predict : cli → infer/cli → read_checkpoint → model_from_checkpoint
          → frame_source（取帧）→ predict_all → predictions.csv
```

## 4. 五个必须记住的数字

| 数字 | 含义 |
| --- | --- |
| **2500 → 2497** | 原始 2500 张，剔除 3 张重复后 2497；train 1748 / val 374 / test 375 |
| **a56f94714dab** | 最终快照指纹；lineage `3b074b3ffd3d → c14c577ea9f2 → a56f94714dab` |
| **8 个模型 / 3 个家族 + 1 个自写** | 316,970（smallcnn）～ 138M（vgg16）；只训过 smallcnn 和 resnet18 |
| **19.94 秒 / 0.2353** | smallcnn 一轮耗时 / 验证准确率（10 类随机基线 0.1） |
| **39 个测试 / 3 道质量门** | ruff check → ruff format --check → pytest，最后一行 `质量门：全绿` |

## 5. 三个最容易被问住的点（答案就在这里）

1. **为什么 `evaluate` / `infer` import 了 `train`？** 复用 `train.dataset`/`train.transforms`，不为两个包再抽一层——这是 `docs/adr/0003` 里写明的"故意不抽象"。
2. **为什么 `model_io` 要独立？** 它是训练与推理之间**唯一契约**（`best.pt` + `plan`）。独立后 `evaluate`/`infer` 不用碰训练脚本，也不产生 `train ↔ evaluate` 循环依赖。
3. **代码和配置谁说了算？** 代码只`@register_xxx`登记"怎么造"，`configs/*.yaml` 决定"用不用、参数多少"。所以加模型/加检查只新增文件，编排代码不动。

## 6. 30 分钟读完的路线

| 分钟 | 做什么 | 产出 |
| ---: | --- | --- |
| 0–3 | 看 `docs/import-graph.png`，数出 7 层 | 心里有层 |
| 3–10 | 读 8 个包的 `__init__.py`（全是 20~40 行的"门面 + 说明"） | 每包一句话 |
| 10–18 | 跟 `prepare` 链，每步记一个函数名 | 半页笔记 |
| 18–26 | 跟 `train` 链，重点看 `session.py` 与 `fit.py` | 半页笔记 |
| 26–30 | 白纸默写第 1 节那张分层图，对照订正 | 一张自己的图 |

> 只追这三条链，实际会碰到的文件约 30 个——剩下 60 多个不用逐个读。

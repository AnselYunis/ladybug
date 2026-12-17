# 架构说明（architecture.md）

`design.md` 讲为什么，这份文件讲**东西在哪、谁依赖谁、改一处要动哪些文件**。
答辩被抽到任何一个模块，都能在这里找到三句话：在哪一层、依赖谁、改了会影响谁。

---

## 1. 目录 → 层

| 目录 | 层 | 职责（一句话） | 依赖谁 |
| --- | --- | --- | --- |
| `src/ladybug/cli.py` | 入口 | 把 `prepare/train/evaluate/compare/predict` 分发给子模块 | 各模块的 `cli.py`（import 放在函数里，启动不加载 torch） |
| `src/ladybug/data/cli.py`、`cli_run.py` | 入口 | `data list/checks/inspect/prepare` 的参数与编排 | `data/*` |
| `src/ladybug/models/__main__.py` | 入口 | `models list/verify/scaffold` | `models/catalog.py`、`zoo/*` |
| `src/ladybug/data/pipeline.py` | 流程 | 扫描 → 剔除 → 检查 → 划分 → 检查 → 统计 → 写盘 | `layouts`、`checks`、`splitters`、`stats`、`artifacts`、`common` |
| `src/ladybug/train/fit.py` | 流程 | 一轮轮训练、早停、存最优 | `session`、`loops`、`plots`、`model_io` |
| `src/ladybug/evaluate/run.py` | 流程 | 读模型包 → 核对数据 → 推理 → 出报告 | `model_io`、`metrics`、`report`、`train.dataset` |
| `src/ladybug/infer/loop.py` | 流程 | 读帧 → 预处理 → 推理 → 记一行 | `frame_source`、`predictor`、`draw` |
| `src/ladybug/data/layouts/` | 能力 | 四种原始组织形式（`filename_prefix` / `class_folders` / `split_folders` / `csv_index`） | `common`+pandas |
| `src/ladybug/data/checks/` | 能力 | 九项检查（可读、尺寸、模式、类别、均衡、重复、短边、覆盖、泄漏） | `common`、`snapshot` |
| `src/ladybug/data/splitters.py` | 能力 | `stratified`（分层随机）、`predefined`（沿用自带划分） | pandas |
| `src/ladybug/data/snapshot.py` | 能力 | 冻结的表 + 内容哈希 + 整表指纹；读图前核对 | `fingerprint`、pandas、Pillow |
| `src/ladybug/data/artifacts.py` | 能力 | 产物怎么写（原子替换）、怎么读（重算指纹） | `snapshot`、`yaml_io` |
| `src/ladybug/data/stats.py` | 能力 | 只用训练集算通道均值方差 | `snapshot` |
| `src/ladybug/models/catalog.py` | 能力 | 读 `models.yaml`、按名字建模型、懒加载 zoo | `registry`、`schema`、`yaml_io` |
| `src/ladybug/models/registry.py` | 能力 | `@register_model("名字")`，并核对第一个参数叫 `num_classes` | `common.registry` |
| `src/ladybug/models/zoo/*.py` | 能力 | 一个家族一个文件：`smallcnn` / `resnet` / `mobilenet_v3` / `vgg` | torch、torchvision |
| `src/ladybug/model_io/plan.py` | 能力 | 预处理方案 = 模型声明 × 数据统计 | `models` |
| `src/ladybug/model_io/checkpoint.py` | 能力 | 模型包读写、格式版本、数据指纹核对 | `models`、`data.artifacts` |
| `src/ladybug/train/dataset.py` | 能力 | 快照 → Dataset / DataLoader | `transforms`、`snapshot` |
| `src/ladybug/train/transforms.py` | 能力 | 按 `plan` 造 torchvision 变换（训练/评估两套） | torchvision |
| `src/ladybug/train/loops.py` | 能力 | 一个 epoch 的训练与评估、批量推理 | torch |
| `src/ladybug/train/session.py` | 能力 | 设备、种子、优化器、调度器、预训练权重 | `model_io`、`dataset`、`models` |
| `src/ladybug/train/plots.py` | 能力 | 训练曲线、混淆矩阵画图 | matplotlib |
| `src/ladybug/evaluate/metrics.py` | 能力 | 准确率/宏 F1/每类 P、R、F1/混淆矩阵 | sklearn |
| `src/ladybug/evaluate/report.py` | 能力 | `report.json` + `report.md` | pandas |
| `src/ladybug/evaluate/compare.py` | 能力 | 多模型对比表 + 结论 | `yaml_io` |
| `src/ladybug/infer/predictor.py` | 能力 | 一张图 → 预处理 → 推理 → 解码 | `model_io.plan`、`transforms` |
| `src/ladybug/frame_source/` | 能力（可整体拷走） | 单图/文件夹/视频/摄像头统一成 `Frame` | 只有自己的子包 + opencv |
| `src/ladybug/common/` | 基础 | 路径、日志、YAML、schema、注册表、运行目录、计时、排版 | 标准库 + pyyaml + pandas |

**基础层的规矩**：`common/` 里不许出现任何业务名词（数据集名、类别名、模型名）。
它的自检方式很简单——把 `common/` 整个删掉，除了 `paths.py` 之外没有一个文件需要改：

```
grep -rn "ladybug\.\(data\|models\|train\|evaluate\|infer\)" src/ladybug/common/
# 期望输出：空
```

---

## 2. 一次运行的数据流

```
原始数据 data/raw/Dataset/<物种>/<物种>_<类型>/*.jpg
   │  layouts.class_folders（取第一级目录当类别）
   ▼
标准表  path / class_name / label
   │  table.standardize（查列、统一斜杠、编号、排序）
   ▼
原始快照（每个文件 sha256 前 16 位 + 整表 12 位指纹）
   │  exclude.yaml 里的决定（人审核后写的）→ dropped.csv
   ▼
检查（before_split：可读/类别/重复/均衡/短边/模式）
   │  splitters.stratified（seed=42，70/15/15）
   ▼
划分后的快照 + 检查（after_split：每份每类 ≥5、跨份泄漏）
   │  stats.channel_mean_std（只用 train）
   ▼
data/processed/ladybug/{index.csv, snapshot.yaml, checks.yaml, dropped.csv}
   │
   ├─ train：读快照 → plan = 模型声明 × 数据统计 → DataLoader → 训练 → best.pt
   ├─ evaluate：读 best.pt → 核对快照指纹 → 推理 → report.md/json
   └─ predict：读 best.pt → 预处理方案原样用 → predictions.csv
```

**每一步只认上一步的产物**：`train` 不知道原始文件长什么样，`evaluate` 不知道训练怎么循环，
`predict` 不知道模型是怎么训出来的。它们只认"快照指纹"和"模型包"这两个契约。

---

## 3. 改一处要动哪些文件（答辩的"现场变更"就考这个）

| 变化 | 要改的文件 | 文件数 | 不改的东西 |
| --- | --- | --- | --- |
| 加一个模型 | `src/ladybug/models/zoo/<家族>.py`（或新增一个）+ `configs/models.yaml` 一段 | 1–2 | 训练、评估、推理、命令行，一行不改 |
| 停用一个模型 | `configs/models.yaml` 里 `enabled: false` | 1 | 代码一行不改 |
| 换数据集 | `configs/datasets.yaml` 加一段（root、类别表、layout、split、checks） | 1 | 代码一行不改 |
| 换组织形式 | 同上，`layout.method` 换成已注册的名字 | 1 | 代码一行不改 |
| 加一项检查 | `data/checks/<新文件>.py` + `configs/datasets.yaml` 一行（+ `checks/__init__.py` 一行 import） | 2–3 | 流水线、报告、命令行 |
| 加一种划分方式 | `data/splitters.py` 里加一个 `@register_splitter` + 配置里选它 | 1–2 | 流水线 |
| 改主指标 | `evaluate/metrics.py` + `evaluate/report.py` 的表头 | 2 | 训练、推理 |
| 改输入尺寸/均值方差 | `configs/models.yaml` 的 `input_size` / `norm` | 1 | 训练代码（预处理方案是算出来的，不是写死的） |
| 改早停耐心/学习率 | 命令行 `--patience` / `--lr` 或 `models.yaml` 的推荐值 | 0–1 | 所有代码 |

这张表就是"可扩展性"的证据：**加东西只新增文件，改东西只改配置**。

---

## 4. 关键约束与它们各自的守卫

| 约束 | 谁在守着 | 破坏了会怎样 |
| --- | --- | --- |
| 代码里没有数据集名/路径/类别表 | 评审 + `grep -rn "Calvia\|data/raw" src/ladybug --include=*.py`（应只命中注释） | 换数据集要改代码，M3 直接扣分 |
| 配置写错启动就报，格式"文件 › 字段: 原因" | `common/schema.py`（`parse`/`check_keys`/`bind_params`） | `tests/unit/test_config.py` 变红 |
| 同一张图不能跨份 | `checks/split.py:split_leakage`（error） | `prepare` 直接失败 |
| 数据对不上不出数字 | `model_io/checkpoint.py:check_same_data` + `pipeline:load_prepared` | `evaluate` 退出码 1，并说明原因 |
| 测试集只用一次 | `evaluate/cli.py` 的 `--final` 开关 | 不加 `--final` 跑 test 直接拒绝 |
| 基础层不 import 业务包 | 上面那条 `grep` | `tests/unit` 里 `import ladybug.common` 会连带 torch |
| 单元测试不读真实数据 | `tests/conftest.py` 现场造 16×16/32×32 小图 | 在别人的机器上跑不起来 |
| 一条命令的质量门 | `scripts/quality.py`（ruff check → ruff format --check → pytest） | 最后一行不是"全绿" |

---

## 5. 产物与目录约定

| 路径 | 内容 | 进 Git？ |
| --- | --- | --- |
| `data/raw/` | 原始数据 + `README.md`（来源、许可）+ `SHA256SUMS` | 否（只留说明与校验和） |
| `data/processed/<数据集>/` | `prepare` 的产物（快照、检查报告、剔除清单） | 否 |
| `runs/train/<时间>_<数据集>_<模型>/` | `settings.yaml` `metrics.csv` `perf.csv` `best.pt` `curves.png` `summary.yaml` | 否 |
| `runs/eval/<时间>_<数据集>_<模型>/` | `report.md` `report.json` `per_class.csv` `confusion_matrix.png` `predictions.csv` `summary.yaml` | 否 |
| `runs/predict/<时间>_<数据集>_<模型>/` | `predictions.csv` `perf.csv` `summary.yaml`（`--save-images` 时还有 `images/`） | 否 |
| `runs/compare/<时间>/` | `compare.csv` `compare.md` | 否 |
| `reports/` | 交给老师看的成品（导出的 PDF/PNG、答辩用的图） | 是 |
| `docs/` | 设计、架构、ADR、分工、自评 | 是 |
| `configs/` | 数据集清单、模型清单 | 是 |

运行目录名里带数据集名和模型名：`runs/train/20261215-101500_ladybug_resnet18/`。
**为什么**：steel-defect 的运行目录只有时间，翻记录时分不清哪个是哪个数据集训的（复盘里的问题之一），
这里直接在目录名上解决。`evaluate` 不写 `--ckpt` 时取 `runs/train/` 下最近的一个，
并把它的数据集、模型、轮次打进日志——要对准某一次训练，就显式写 `--ckpt`。

# 设计说明（design.md）

这份文档写的是**为什么这样设计**。代码写"怎么做"，这里写"考虑的什么、选了什么、代价是什么"。
答辩时被指到任何一个模块，文档、代码、口头讲的应该是一回事。

---

## 1. 场景：谁在什么时候、拿分类结果做什么决定

**谁**：野外观察的志愿者 / 自然观察 App 的用户。拍完一张瓢虫照片，想知道这是哪一种。

**什么时候**：上传照片的那一刻。物种鉴定需要看鞘翅斑纹、前胸背板、体型，非专业用户经常认错。

**拿结果做什么决定**：

| 分类结果 | 系统动作 | 用户动作 |
| --- | --- | --- |
| 置信度 ≥ 0.8，且 Top-1 与 Top-2 差距 ≥ 0.3 | 自动填物种名，标记"建议" | 确认，或点"不对" |
| 置信度 < 0.8 | 不填，只给 Top-3 候选 | 自己挑一个，或补拍一张 |
| 输入不合格（坏的、太小的、不是瓢虫） | 拒绝，说明原因 | 重拍 |

主指标与决策直接挂钩：**宏 F1**（10 类等权）+ **每类召回**。因为 10 个类别在真实观察里出现的频率不同，
但每一个物种的记录都有价值，不能靠"把大部分图判成七星瓢虫"来刷准确率。

### 哪种错分更贵

把**常见种误判成罕见种**更贵：一条错误的罕见种记录会进入生物多样性数据库，
审核、撤销的成本比"漏报一次"高得多（假阳性难清理，假阴性只是少一条记录）。
所以罕见种那一类的**精确率**要盯住，常见种那一类的**召回率**要盯住；
两类冲突时，宁可给 "Top-3 + 拒识"，也不硬猜。

### 至少三条"这次不做什么"

1. **不做目标检测 / 分割**。输入假定已经裁到主体附近。野外照片里瓢虫可能只占很小一块，
   正确的做法是先检测再分类，属于下一步（本组在 ADR-0003 里说明为什么不在这一版做）。
2. **不做物种之外的属性**：龄期、性别、是否被寄生、是否交配，都不在 10 个标签里。
3. **不做在线学习 / 增量训练**。模型包一旦训练完就冻结，新数据积累到一定量再整体重训。
4. **不做 Web / 移动端**。交付到命令行 `predict` + `predictions.csv`，前端由使用方自己接。
5. **不追求 SOTA 分数**。2200 张训练图、没有 GPU 也要能跑通；分数只用来回答"比基线好多少"。

---

## 2. 数据集说明

| 项目 | 内容 |
| --- | --- |
| 名称 | Ladybird Image Dataset（瓢虫图像数据集） |
| 来源 | iNaturalist 观察记录整理，CC0 公共领域 |
| 许可 | CC0 1.0（可商用、可再分发，无需署名；本项目仍标注作者） |
| 作者 | Riolan Pratama、David Thimotius Rarung |
| 获取方式 | 公开下载（Kaggle / 作者发布页），无需登录；解压后就是 `Dataset/` 目录 |
| 规模 | 10 类 × 250 张 = **2500 张**；111.1 MB |
| 类别 | 10 个物种（见 `configs/datasets.yaml` 的 `classes`，顺序即标签编号 0–9） |
| 图像类型 | Closeup（特写）1000 张 jpg / Far（远景）1000 张 jpg / Sketch（手绘）500 张 png |
| 原始组织 | `Dataset/<物种>/<物种>_<类型>/*.jpg|png`，类别在**第一级**目录，类型在第二级 |
| 自带划分 | 无。由本项目按 70/15/15 分层随机划分，种子 42 |
| 原始文件 sha256 | 逐文件见 `data/raw/SHA256SUMS`；`metadata.csv` 的 sha256 见 README |

### 已知风险（体检结论见 `dataset_report.md`）

1. **域偏移（最大的风险）**：特写图里瓢虫占画面大半，远景图里只占很小一块，手绘图则是线稿。
   三类的尺寸也不一样：Closeup 中位数 217px、Far 中位数 766px。
   "全部缩到 224×224"会把远景里的小瓢虫缩没，也会把特写里仅有 48×48 的图放大成糊图。
   → 主指标按类型分别看；训练集里三类都进，测试集也保证三类都有（分层划分保证每份每类 ≥ 5 张）。
2. **近似重复**：3 组图内容完全相同（都在 Far），分散在 2 个物种里。
   不处理的话，分层随机划分可能把一对副本拆到 train / test，指标会虚高。
   → 检查项 `duplicate_content` 报出来，人工审核后写进 `exclude`（3 张副本），剔除原因写在配置里。
3. **小图**：17 张 Closeup 短边小于 64px（最小 48×48）。
   → 新增检查项 `min_short_side` 报警告；这些图不删（删了更少），但训练时会被放大，模型学到的是噪声。
4. **背景捷径**：Far 类图的背景占比极高，模型可能靠"绿色背景 + 小点"分类，而不是靠瓢虫本身。
   → 用 Grad-CAM 抽查（列入下一步，不在这一版的基础范围）。
5. **标注噪声**：iNaturalist 的物种名来自社区鉴定，个别图可能本身标错。
   → 检查项只能发现"同类不同名"的矛盾，发现不了"全都标错"，所以报告里要写清这个上限。
6. **类别均衡但类型不均衡**：每类 250 张，但 Sketch 只有 50 张/类。
   按类型看指标时，Sketch 那一档的样本量小，波动大，不能拿它单独下结论。

---

## 3. 主指标与基线

| 指标 | 值 | 怎么算的 |
| --- | --- | --- |
| 主指标 | **宏 F1**（macro-F1，10 类等权） | `sklearn.metrics.f1_score(average="macro")` |
| 辅助指标 | 准确率、每类精确率/召回率、混淆矩阵 | `evaluate` 产物 `report.md` / `report.json` |
| 朴素基线 · 多数类 | 准确率 **0.100**，宏 F1 **0.018** | 全部判成同一类：该类 precision=0.1、recall=1 → F1≈0.18；其余 9 类 F1=0 → 宏 F1=0.018 |
| 朴素基线 · 随机猜 | 准确率 **0.100**，宏 F1 ≈ **0.10** | 均匀随机，每类期望 F1≈0.1 |

**为什么不用准确率当主指标**：10 类等量时准确率看着直观，但它掩盖两件事——
(1) 某一类整体崩掉只损失 10% 的准确率；(2) 测试集若被 Closeup 主导，准确率高不代表野外能用。
宏 F1 让 10 类等权，配合每类召回，才能回答"罕见种会不会被漏掉"。

**怎么算"比基线好"**：宏 F1 减 0.018（多数类基线）才是模型真正带来的信息量。
低于 0.10 说明模型还不如随机猜，必须回去查数据或预处理，而不是继续调参。

---

## 4. 架构：分层、依赖方向、契约

四层，依赖只往下。上层可以 import 下层，下层绝不 import 上层（`tests/unit/test_cli.py` 与
`docs/self-assessment.md` 里的破坏实验 B 都盯着这条）。

```
┌──────────────────────────────────────────────────────────────┐
│ 入口层  cli.py（prepare / train / evaluate / compare / predict）│  只解析参数、转交，不写业务
│         data/cli.py  models/__main__.py  各模块自带的命令行      │
├──────────────────────────────────────────────────────────────┤
│ 流程层  data/pipeline.py   train/fit.py    evaluate/run.py     │  只编排步骤，不实现细节
│         infer/loop.py      data/cli_run.py                     │
├──────────────────────────────────────────────────────────────┤
│ 能力层  layouts/ checks/ splitters/ stats/ artifacts/  snapshot │  一件事一个文件，互不知道对方
│         models/catalog.py  models/zoo/（一个家族一个文件）       │
│         model_io/（模型包 + 预处理方案）  train/dataset|transforms│
│         evaluate/metrics|report|compare   infer/predictor       │
├──────────────────────────────────────────────────────────────┤
│ 基础层  common/{paths,logger,yaml_io,schema,registry,run_dir,   │  不 import 任何业务包
│         naming,perf,text}                                       │
└──────────────────────────────────────────────────────────────┘
```

**依赖方向**（箭头 = import）：

```
cli ─→ train.cli / evaluate.cli / infer.cli / data.cli / models.__main__
train ─→ model_io, data, models, common
evaluate ─→ model_io, data, models, common, train.{dataset,transforms,loops,plots}   ← 见 ADR-0003
infer ─→ model_io, frame_source, common, train.{dataset,transforms}
model_io ─→ data, models, common
data ─→ common
models ─→ common
frame_source ─→ （只有自己的子包，不依赖本项目任何东西，可整体拷走）
common ─→ （只有标准库 + pyyaml + pandas）
```

### 主要产物的契约：谁写、谁读、有哪些字段

| 产物 | 谁写 | 谁读 | 关键字段 |
| --- | --- | --- | --- |
| 标准表（内存里的 DataFrame） | `data/layouts/*` 产出 → `data/table.standardize` 定型 | 检查、划分、统计 | `path`（相对 root、正斜杠）、`class_name`、`label`（0..n-1，未知 −1）、可选 `source_split` |
| 快照 `data/processed/<数据集>/` | `prepare`（`artifacts.write_outputs`） | `train`、`evaluate`、`predict`（核对真实类别） | `index.csv`（含 `content_hash`、`split`）、`snapshot.yaml`（整表指纹、划分指纹、类别表、配置指纹、均值方差、lineage）、`checks.yaml`、`dropped.csv` |
| 模型包 `runs/train/<运行>/best.pt` | `train`（`model_io.save_checkpoint`） | `evaluate`、`predict` | `format`、`model_name`、`model_options`、`plan`（预处理方案）、`data`（数据集名、类别表、显示名、配置指纹、快照指纹、各份指纹）、`meta`、`state_dict` |
| 评估报告 `runs/eval/<运行>/` | `evaluate` | 人、`compare` | `report.md`、`report.json`、`per_class.csv`、`confusion_matrix.png`、`predictions.csv`、`summary.yaml` |
| 预测结果 `runs/predict/<运行>/predictions.csv` | `predict` | 人 | `source`、`filename`、`frame_index`、`pred`、`name`、`prob`、`true`、`split` |

**一句话规矩**：产物只由上一层写，只有声明过的消费者读；写之前不校验、读之后不核对的字段，等于没有契约。

---

## 5. 关键设计决定（详见 `docs/adr/`）

| ADR | 决定 | 代价 |
| --- | --- | --- |
| [0001](adr/0001-config-single-source.md) | 事实只写一处：类别表/路径/超参/检查参数全在 `configs/`，读取即校验 | 配置字段多，改结构要同步改 schema 与测试 |
| [0002](adr/0002-model-package-contract.md) | 模型包是训练与推理之间唯一的约定，评估/推理先核对数据指纹 | 换数据必须重训；模型包比纯权重文件大 |
| [0003](adr/0003-what-we-deliberately-did-not-abstract.md) | 故意不抽象的地方：evaluate 复用 train 的 Dataset/transforms、不做插件化引擎、不做实验追踪 | 评估/推理仍依赖 train 包；扩展项 X2 不能认领 |
| [0004](adr/0004-one-dataset-config-file.md) | 数据集配置先放在一份 `configs/datasets.yaml`，不按数据集分目录 | 数据集变多时文件会变长；X4 不可认领 |

---

## 6. 这一版的和解：做到了什么、没做到什么

**做到了**：一条命令装好；`prepare / train / evaluate / compare / predict` 五个动作走同一个入口；
加模型只新增 `zoo/*.py` + 一段配置；加检查只新增一个文件 + 一行配置；
数据对不上就拒绝出数字；报告由代码生成；单元测试不读真实数据；一条命令跑质量门。

**没做到（写在这里，不装作没有）**：

- `evaluate` / `infer` 仍 import `train.dataset`、`train.transforms`（ADR-0003，扩展项 X2 未认领）。
- 没有实验追踪（MLflow / TensorBoard），只有每次运行一个目录 + `summary.yaml`。
- 没有 Grad-CAM、没有跨域（Closeup→Far/Sketch）专门评估，这两项是下一步。
- 数据集只有一份配置文件（ADR-0004），还没有做到"每数据集一个目录"。
- Sketch 只有 500 张，按类型看指标时样本量不够，结论只能当趋势。

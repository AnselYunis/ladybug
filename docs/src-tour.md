# 源码导读（src-tour.md）

> 这份文档带你走一遍 `src/ladybug/` 里的全部代码：**9 个包、94 个 `.py`、约 7200 行**。
> 目标不是逐行读完，而是知道“每个文件负责什么、想改东西该翻哪里”。
> 阅读顺序见第 10 节；急着交作业只看第 0、8、9 节也够用。

---

## 目录

- [0. 总览：分层与规模](#0-总览分层与规模)
- [1. common/ —— 地基层](#1-common--地基层)
- [2. data/ —— 数据流水线](#2-data--数据流水线)
- [3. models/ —— 模型清单与模型库](#3-models--模型清单与模型库)
- [4. model_io/ —— 训练与推理之间的桥](#4-model_io--训练与推理之间的桥)
- [5. train/ —— 训练](#5-train--训练)
- [6. evaluate/ 与 infer/](#6-evaluate-与-infer)
- [7. frame_source/ —— 输入源](#7-frame_source--输入源)
- [8. 追码路线：一条命令经过哪些文件](#8-追码路线一条命令经过哪些文件)
- [9. 想改什么，翻哪个文件](#9-想改什么翻哪个文件)
- [10. 建议的阅读顺序](#10-建议的阅读顺序)
- [11. 附：完整文件清单](#11-附完整文件清单)

---

## 0. 总览：分层与规模

```
src/ladybug/
├── __init__.py            包说明：分层与职责写在开头
├── cli.py                 全项目唯一的命令行入口（分发 7 个命令）
│
├── common/         11 个   1272 行   地基：路径、日志、配置校验、注册表、计时……
├── data/           29 个   1582 行   数据流水线（最大的一个）
├── models/         10 个    812 行   模型清单 + 模型库 zoo/
├── model_io/        3 个    197 行   模型包 best.pt + 预处理方案
├── train/          10 个    624 行   训练
├── evaluate/        7 个    405 行   评估 + 对比
├── infer/           7 个    399 行   推理
├── frame_source/   15 个   1823 行   输入源：图片 / 文件夹 / 摄像头 / 视频
```

依赖方向：

```
cli  ──┬─→ train ────┐
       ├─→ evaluate ─┼─→ model_io ─→ models ─→ data ─→ common
       └─→ infer ────┘
frame_source（独立子包，谁都能用，不依赖上面任何一个）
```

规则只有一条：**依赖只准往下**。上层的包可以 import 下层，反过来不行。
好处很实际：改数据检查不用碰训练代码；停用某个模型家族，它根本不会被 import。

各包一句话职责：

| 包 | 一句话 | 什么时候会读它 |
| --- | --- | --- |
| `common` | 跟业务无关的脚手架 | 需要日志、路径、配置校验时 |
| `data` | 从原始图片到一份可信的快照 | 改数据、加检查、调划分比例 |
| `models` | 有哪些模型、怎么造 | 加模型、改输入尺寸或推荐超参 |
| `model_io` | 模型包的读写 + 预处理方案 | 改模型包内容、排查“训练和推理不一致” |
| `train` | 训练 | 调超参、改增强、改训练循环 |
| `evaluate` | 评估与对比 | 改指标口径、改报告格式 |
| `infer` | 推理（图片 / 文件夹 / 视频 / 摄像头） | 改预测输出、加标注 |
| `frame_source` | 输入源抽象 | 加新的输入来源 |

---

## 1. common/ —— 地基层

跟“瓢虫”“分类”完全无关，任何项目都能搬走用。

| 文件 | 行数 | 作用 |
| --- | --- | --- |
| `paths.py` | 92 | 项目里所有路径的唯一定义处：根目录、`configs/`、`runs/`、`logs/`、`data/`。还有 `rel()`：把绝对路径缩成相对路径，日志里好看 |
| `logger.py` | 132 | 日志系统。控制台彩色精简版；文件里带 `文件名:行号:函数名`，出问题能直接跳到代码。启动时打印环境横幅（系统、Python 版本、阶段、日志路径、级别） |
| `run_dir.py` | 71 | 一次运行 = 一个目录：建 `runs/<阶段>/<时间>_<数据集>[_<模型>]/`，同时起同名的日志文件；两个名字**故意保持一致**，方便互相对照 |
| `yaml_io.py` | 195 | 所有 YAML 的读写。读用 `safe_load`（只读数据、不执行文件里的代码），写的时候保持中文不转义 |
| `schema.py` | 227 | 配置校验引擎：`check_keys`（拼错的键要报出位置）、`bind_params`（按函数签名绑参数）、`parse`（类型转换）。**“配置该长什么样”只写一次**，写在 dataclass 或函数签名的类型标注里 |
| `registry.py` | 93 | 通用注册表：“名字 → 实现”的花名册，支持注册、查询、列出“声明在哪一行” |
| `perf.py` | 229 | 计时工具：`StageTimer` 分段计时、显存读取、分段耗时表。训练日志里“第 1 轮分段耗时”就是它 |
| `recorder.py` | 63 | 写 CSV：`metrics.csv`、`perf.csv` 每轮一行，**立刻写入文件**——中途 Ctrl+C 也不丢已跑完的轮次 |
| `naming.py` | 47 | 名字拼接：`new_run_id()`（时间戳）、`safe_part()`（空格和斜杠换成中划线）、`run_stem()`（`train_<时间>_<数据集>_<模型>`） |
| `text.py` | 113 | 终端表格打印。解决“汉字占 2 格、`str.ljust` 按 1 格算导致表格歪掉” |
| `__init__.py` | 10 | 包的说明与对外导出 |

---

## 2. data/ —— 数据流水线

项目里最厚的一层（29 个文件），但**每个文件都很小**：一个文件只做一件事。

### 2.1 入口与编排

| 文件 | 行数 | 作用 |
| --- | --- | --- |
| `cli.py` | 67 | 数据模块的命令行：`list`、`checks`（纯查询，秒回） |
| `cli_run.py` | 53 | 真正干活的 `inspect`、`prepare` 两个命令 |
| `pipeline.py` | 95 | `prepare()` 只负责**编排**：扫描 → 剔除 → 划分前检查 → 划分 → 划分后检查 → 统计 → 写盘。具体怎么扫怎么查都在别的文件里 |
| `config.py` | 98 | 读 `configs/datasets.yaml` → 每个数据集一个 `DatasetConfig` |
| `config_model.py` | 91 | 数据集配置“长什么样”：两层 dataclass（原始字段 → 校验后的形态） |
| `steps.py` | 76 | 流水线的四步：`scan`、`apply_exclusions`、`check_before_split`、`split`。**每一步只吃快照、吐快照**，可以单独调用、单独测试 |
| `__main__.py` | 8 | 让 `uv run python -m ladybug.data …` 能跑 |

### 2.2 两份契约（整个 data 包的地基）

| 文件 | 行数 | 作用 |
| --- | --- | --- |
| `table.py` | 52 | **标准表**：不管磁盘上怎么放，扫完都变成同一种表（`path`、`class_name`、`label`、`source_split`…） |
| `snapshot.py` | 100 | **快照**：冻结的表 + 每个文件的内容哈希 + 整体指纹。检查、划分、统计**只认快照**，不直接读磁盘 |
| `derive.py` | 42 | 从一个快照派生新快照：只能“删行”或“加列”，不能改已有格子（保证可追溯，S0→S1→S2 就是这条链） |
| `fingerprint.py` | 43 | 两种“身份证”：单文件的 `content_hash`（sha256 前 16 位）、整表的 `fingerprint`（排序后再哈希） |

### 2.3 怎么认文件 / 怎么划分 / 怎么统计

| 文件 | 行数 | 作用 |
| --- | --- | --- |
| `layouts/base.py` | 43 | 组织形式注册表 + 所有扫描函数共用的 `list_files()`（递归找文件、跳过隐藏项、排序） |
| `layouts/builtin.py` | 51 | 四种实现：`class_folders`（本项目用的）、`filename_prefix`、`split_folders`、`csv_index` |
| `layouts/__init__.py` | 19 | 对外接口：导入本包即注册四种内置形式 |
| `splitters.py` | 100 | 划分方法：`stratified`（分层随机，`sklearn`，拒绝未知标签和内容重复）、`predefined`（沿用自带划分）；另有 `check_params` 校验参数 |
| `stats.py` | 36 | 归一化用的像素均值、标准差（0～1 尺度）；标准差为 0 会报错拦住 |

### 2.4 数据检查（9 项）

| 文件 | 行数 | 作用 |
| --- | --- | --- |
| `checks/registry.py` | 64 | 检查项的注册表，以及“配置里写的一项检查”（`CheckSpec`）怎么校验 |
| `checks/report.py` | 82 | 检查的结果：一项 → `CheckResult`；一组 → `CheckReport` |
| `checks/runner.py` | 61 | 聚合执行：在同一个快照上依次跑完计划里的检查项，汇总成一份报告 |
| `checks/decode.py` | 33 | **把每张图完整解码一遍**，得到宽/高/颜色模式/能否解码——整个数据集只解码一遍 |
| `checks/image.py` | 45 | 图像三项：可读性、短边、颜色模式（都用 `decode` 的结果） |
| `checks/labels.py` | 55 | 类别三项：类别已知、重复内容、类别均衡（只看表和哈希，不解码，很快） |
| `checks/split.py` | 35 | 划分之后才能做的两项：每份每类至少 5 张、同一张图不能跨份 |
| `checks/findings.py` | 46 | 一条“发现” = 级别 + 人能读懂的消息 + 涉及的样本。检查项只产出它，不做任何处理 |
| `checks/resolution.py` | 34 | 把“错误 / 警告”转成人能读的处置建议 |
| `checks/__init__.py` | 17 | 对外接口：导入本包即注册九个检查项 |

### 2.5 写产物 / 给人审核

| 文件 | 行数 | 作用 |
| --- | --- | --- |
| `artifacts.py` | 84 | 写 `index.csv`、`snapshot.yaml`、`checks.yaml`、`dropped.csv`（先写临时文件再改名，避免写一半）；读回时重新算指纹 |
| `review.py` | 29 | 从检查报告生成一段 `exclude` 草稿，**交给人审核**——不自动删数据 |

---

## 3. models/ —— 模型清单与模型库

分工：**代码说“怎么造”，配置说“用不用、要什么输入、推荐超参”。**

| 文件 | 行数 | 作用 |
| --- | --- | --- |
| `catalog.py` | 294 | 读 `configs/models.yaml`。读的时候就把拼错的键、类型、取值范围、重名全查一遍；`build_model()` 按名字造模型（懒加载，停用的家族根本不会被 import） |
| `registry.py` | 56 | “代码一侧”：`@register_model("resnet18")` 只登记“怎么造”，不写任何元数据 |
| `__main__.py` | 178 | 三个子命令：`models`（只读 YAML，不需要 torch）、`models verify`（真造一遍、跑一次前向）、`models scaffold`（打印待粘贴的 YAML 片段） |
| `__init__.py` | 41 | 对外接口：`build_model`、`get_model_info`、`list_models` |
| `zoo/smallcnn.py` | 44 | 从零训练的小 CNN：4 个“卷积+BN+ReLU+池化”块 → 全局平均池化 → Dropout → 全连接，31.7 万参数 |
| `zoo/resnet.py` | 37 | ResNet-18/34/50，只用 `make_builder` 声明“分类头叫什么、怎么换” |
| `zoo/vgg.py` | 36 | VGG-11/16 |
| `zoo/mobilenet_v3.py` | 36 | MobileNetV3-Large/Small |
| `zoo/_torchvision.py` | 67 | 公共部分：加载 ImageNet 权重（失败降级为随机初始化并警告）、冻结主干、换分类头 |
| `zoo/__init__.py` | 23 | 规定：这个目录只放模型实现，不以下划线开头的文件就是模型 |

---

## 4. model_io/ —— 训练与推理之间的桥

只有 169 行，但它是全项目**最重要的契约**：`evaluate` 和 `infer` 不需要知道训练脚本，拿到模型包就能用。

| 文件 | 行数 | 作用 |
| --- | --- | --- |
| `checkpoint.py` | 118 | 存/读 `best.pt`：权重 + 模型名 + 建模参数 + 预处理方案 + 数据指纹 + 来历。`check_same_data()` 负责“数据对不上就停”，不给不可信的数字 |
| `plan.py` | 42 | 算预处理方案：`models.yaml` 要什么输入 × `snapshot.yaml` 的均值方差 → 通道数 / 尺寸 / 均值 / 标准差 / 填充值 |
| `__init__.py` | 37 | 对外接口：`save_checkpoint`、`read_checkpoint`、`model_from_checkpoint`… |

---

## 5. train/ —— 训练

| 文件 | 行数 | 作用 |
| --- | --- | --- |
| `cli.py` | 116 | 命令行参数 → `TrainSettings` → 跑完整流程 → 写 `settings.yaml` / `summary.yaml` |
| `session.py` | 95 | 一次训练的所有准备：固定种子、选设备、决定混合精度、合并 lr/batch、算预处理方案、建 DataLoader、造模型、造优化器和学习率调度器 |
| `dataset.py` | 77 | 从快照到 DataLoader：`SnapshotDataset`（按需读图，不预先解码）+ `build_loaders`（train 打乱，val/test 不打乱、批大一倍） |
| `transforms.py` | 43 | 增强流水线：缩放到模型尺寸 → 翻转/旋转/颜色抖动 → 归一化 → 随机擦除 |
| `loops.py` | 69 | 三个循环：`train_one_epoch`（四个阶段分别计时）、`evaluate`（不计算梯度）、`predict` |
| `fit.py` | 107 | 训练主循环：每轮写 CSV、验证更好就存模型包、连续不提升就早停、Ctrl+C 不丢成果、最后画曲线 |
| `plots.py` | 47 | 训练曲线存成 `png`（图上用英文：matplotlib 默认字体不带中文，会变成方框） |
| `env.py` | 36 | 选设备（`auto` = cuda / mps / cpu）、固定随机种子 |
| `__init__.py` / `__main__.py` | 18 / 16 | 包说明、模块入口 |

---

## 6. evaluate/ 与 infer/

### 6.1 evaluate/ —— 评估与对比

| 文件 | 行数 | 作用 |
| --- | --- | --- |
| `run.py` | 70 | 拿一个模型包，在某一份数据（默认 test）上评估。只认模型包：模型名、预处理方案、类别表全从里面读 |
| `metrics.py` | 59 | 指标计算：准确率、宏 F1、每类 precision/recall/F1、混淆矩阵、多数类基线 |
| `report.py` | 90 | 写两份报告：`report.json`（给程序、给对比表）和 `report.md`（给人看） |
| `compare.py` | 89 | 把 `runs/eval/` 下的最终评估汇总成 `compare.csv` + `compare.md`，并写出结论（谁快、谁准、差多少） |
| `cli.py` | 75 | `evaluate --split val/test`；用测试集必须加 `--final`，提示这一份数据只能用一次 |
| `__init__.py` / `__main__.py` | 6 / 16 | 包说明、模块入口 |

### 6.2 infer/ —— 推理

| 文件 | 行数 | 作用 |
| --- | --- | --- |
| `predictor.py` | 75 | 推理的“发动机”：一张 BGR 图 → 预处理 → 前向 → softmax → 类别和置信度 |
| `loop.py` | 100 | 预测主循环：输入是单图 / 文件夹 / 视频 / 摄像头，统统交给 `frame_source`，这里只写一个循环 |
| `draw.py` | 34 | 把结果写回图上（OpenCV 不支持中文，图上写类别代码，中文名进日志和 CSV） |
| `truth.py` | 32 | 顺手核对：如果这张图在快照里登记过，查出真实类别和所属份，一起写进 CSV |
| `cli.py` | 131 | `predict` 命令：`--source`、`--model`、`--out`、`--limit`… |
| `__init__.py` / `__main__.py` | 20 / 7 | 包说明、模块入口 |

---

## 7. frame_source/ —— 输入源

从项目迁移过来的独立子包（15 个文件、1512 行），跟分类逻辑完全解耦：它只负责“把帧一帧一帧交出来”。

| 文件 | 行数 | 作用 |
| --- | --- | --- |
| `core/base.py` | 203 | `FrameSource` 协议（抽象基类）：`open` / `read` / `close`、帧率、尺寸、说明 |
| `core/config.py` | 172 | 每种源一个配置类。配置类身兼两职：既是数据，也是“配置长什么样”的说明 |
| `core/registry.py` | 165 | 源注册表：“配置类型 → 源类”，本模块可扩展性的核心 |
| `core/types.py` | 134 | 数据类型：一帧（`Frame`）、一帧的说明（`FrameInfo`）等 |
| `sources/image.py` | 187 | 单张图 / 文件夹（`recursive=True` 时递归子目录，按相对路径自然排序） |
| `sources/camera.py` | 138 | 摄像头源；纯数字字符串（`"0"`、`"1"`）也当作默认摄像头 |
| `sources/video.py` | 147 | 本地视频文件，或 rtsp / rtmp / http(s) 网络流 |
| `sources/image_list.py` | 69 | 任意多张图片（可来自不同文件夹），按给定顺序逐张产出 |
| `wrappers/threaded.py` | 234 | `ThreadedSource`：把任意源的“读帧”放到后台线程，避免读盘拖慢推理 |
| `factory.py` | 36 | 唯一入口 `create_frame_source(...)`：给字符串或配置对象，拿回一个源 |
| `__main__.py` | 187 | 综合自检：每种源都跑一遍（`--camera` 顺便测摄像头） |
| 其余 `__init__.py` | 5–77 | 各层门面：类型、配置、协议、注册表统一导出 |

---

## 8. 追码路线：一条命令经过哪些文件

**`prepare`（七步）**

```
cli.py → data/cli_run.py → pipeline.prepare()
  ①扫描    layouts/list_files → table.standardize → snapshot.create
  ②剔除    steps.apply_exclusions → derive
  ③检查    checks/（6 项）→ report
  ④划分    steps.split → splitters.stratified
  ⑤再检查  checks/（2 项）
  ⑥统计    stats.channel_mean_std
  ⑦写盘    artifacts.write_outputs（index.csv / snapshot.yaml / checks.yaml / dropped.csv）
```

**`train`**

```
cli.py → train/cli.py
  → data/artifacts.load_prepared（校验配置指纹 + 索引指纹）
  → train/session.open_session
        env.set_seed / pick_device
        model_io/plan.preprocess_plan（models.yaml × snapshot.yaml）
        models/catalog.build_model + get_model_info
        train/dataset.build_loaders + train/transforms.build_transforms
        AdamW + 余弦退火
  → train/fit.fit
        每轮：train/loops.train_one_epoch → evaluate → scheduler.step
             common/recorder 写 metrics.csv / perf.csv
             验证更好 → model_io/checkpoint.save_checkpoint
  → train/plots.plot_curves + summary.yaml
```

**`predict`**

```
cli.py → infer/cli.py
  → model_io/checkpoint.read_checkpoint（权重 + 方案 + 类别表）
  → frame_source（出帧：图 / 文件夹 / 视频 / 摄像头）
  → infer/predictor（用 train/transforms 同一套预处理）
  → infer/loop → infer/draw（画框）+ CSV
              → infer/truth（如果在快照里，查出真实类别一起写）
```

---

## 9. 想改什么，翻哪个文件

| 想改 | 看这里 | 要不要改代码 |
| --- | --- | --- |
| 类别、路径、划分比例、检查项、剔除样本 | `configs/datasets.yaml` | 不用 |
| 加/停用模型、改输入尺寸、改推荐 lr / batch | `configs/models.yaml` | 不用 |
| 加一种模型 | `models/zoo/xxx.py` + `models.yaml` 一段 | 少量 |
| 加一种数据检查 | `data/checks/` 里新增函数 + `@register_check` | 少量 |
| 加一种数据组织形式 | `data/layouts/builtin.py` + `@register_layout` | 少量 |
| 改数据增强策略 | `train/transforms.py` | 是 |
| 改训练循环（比如加梯度裁剪） | `train/loops.py` | 是 |
| 改指标或报告格式 | `evaluate/metrics.py`、`evaluate/report.py` | 是 |
| 改预测输出（画框、颜色、阈值） | `infer/draw.py`、`infer/predictor.py` | 是 |
| 加一种输入来源 | `frame_source/sources/` 里新增源 + 注册 | 少量 |
| 改模型包内容（比如加训练配置全量） | `model_io/checkpoint.py` | 是（小心：格式版本要一起改） |

---

## 10. 建议的阅读顺序

不必从头读到尾。按这个顺序，半天能通：

1. `src/ladybug/__init__.py`（15 行）——把分层和职责写在开头
2. `src/ladybug/cli.py`（81 行）——7 个命令怎么分发
3. `data/pipeline.py`（95 行）——prepare 的七步全貌
4. `data/snapshot.py` + `data/table.py`（100 + 52 行）——两份契约，data 包的地基
5. `train/fit.py`（107 行）——训练循环，配合 `train/loops.py` 看
6. `model_io/checkpoint.py`（118 行）——最重要的契约，理解它就知道为什么推理不需要训练脚本
7. `evaluate/run.py` + `infer/loop.py`——看它们怎么“只会用模型包”
8. 最后再碰 `frame_source/`（最大但最独立，可以先跳过）

**不建议的读法**：从 `common/` 一个个读下去。它们是被调用的工具，先看调用方（pipeline / fit / checkpoint）再看工具，理解更快。

---

## 11. 附：完整文件清单

见本文件末尾的表格（按路径排序，附行数），用于快速定位“这个文件在哪、有多大”。

共 94 个 .py 文件、7247 行：

| 文件 | 行数 |
| --- | ---: |
| `src/ladybug/__init__.py` | 17 |
| `src/ladybug/cli.py` | 116 |
| `src/ladybug/common/__init__.py` | 10 |
| `src/ladybug/common/logger.py` | 132 |
| `src/ladybug/common/naming.py` | 47 |
| `src/ladybug/common/paths.py` | 92 |
| `src/ladybug/common/perf.py` | 229 |
| `src/ladybug/common/recorder.py` | 63 |
| `src/ladybug/common/registry.py` | 93 |
| `src/ladybug/common/run_dir.py` | 71 |
| `src/ladybug/common/schema.py` | 227 |
| `src/ladybug/common/text.py` | 113 |
| `src/ladybug/common/yaml_io.py` | 195 |
| `src/ladybug/data/__init__.py` | 23 |
| `src/ladybug/data/__main__.py` | 8 |
| `src/ladybug/data/artifacts.py` | 84 |
| `src/ladybug/data/checks/__init__.py` | 17 |
| `src/ladybug/data/checks/decode.py` | 33 |
| `src/ladybug/data/checks/findings.py` | 46 |
| `src/ladybug/data/checks/image.py` | 45 |
| `src/ladybug/data/checks/labels.py` | 55 |
| `src/ladybug/data/checks/registry.py` | 64 |
| `src/ladybug/data/checks/report.py` | 82 |
| `src/ladybug/data/checks/resolution.py` | 34 |
| `src/ladybug/data/checks/runner.py` | 61 |
| `src/ladybug/data/checks/split.py` | 35 |
| `src/ladybug/data/cli.py` | 67 |
| `src/ladybug/data/cli_run.py` | 53 |
| `src/ladybug/data/config.py` | 98 |
| `src/ladybug/data/config_model.py` | 91 |
| `src/ladybug/data/derive.py` | 42 |
| `src/ladybug/data/fingerprint.py` | 43 |
| `src/ladybug/data/layouts/__init__.py` | 19 |
| `src/ladybug/data/layouts/base.py` | 43 |
| `src/ladybug/data/layouts/builtin.py` | 51 |
| `src/ladybug/data/pipeline.py` | 95 |
| `src/ladybug/data/review.py` | 29 |
| `src/ladybug/data/snapshot.py` | 100 |
| `src/ladybug/data/splitters.py` | 100 |
| `src/ladybug/data/stats.py` | 36 |
| `src/ladybug/data/steps.py` | 76 |
| `src/ladybug/data/table.py` | 52 |
| `src/ladybug/evaluate/__init__.py` | 6 |
| `src/ladybug/evaluate/__main__.py` | 16 |
| `src/ladybug/evaluate/cli.py` | 75 |
| `src/ladybug/evaluate/compare.py` | 89 |
| `src/ladybug/evaluate/metrics.py` | 59 |
| `src/ladybug/evaluate/report.py` | 90 |
| `src/ladybug/evaluate/run.py` | 70 |
| `src/ladybug/frame_source/__init__.py` | 80 |
| `src/ladybug/frame_source/__main__.py` | 187 |
| `src/ladybug/frame_source/core/__init__.py` | 54 |
| `src/ladybug/frame_source/core/base.py` | 203 |
| `src/ladybug/frame_source/core/config.py` | 172 |
| `src/ladybug/frame_source/core/registry.py` | 165 |
| `src/ladybug/frame_source/core/types.py` | 134 |
| `src/ladybug/frame_source/factory.py` | 36 |
| `src/ladybug/frame_source/sources/__init__.py` | 10 |
| `src/ladybug/frame_source/sources/camera.py` | 138 |
| `src/ladybug/frame_source/sources/image.py` | 187 |
| `src/ladybug/frame_source/sources/image_list.py` | 69 |
| `src/ladybug/frame_source/sources/video.py` | 147 |
| `src/ladybug/frame_source/wrappers/__init__.py` | 7 |
| `src/ladybug/frame_source/wrappers/threaded.py` | 234 |
| `src/ladybug/infer/__init__.py` | 20 |
| `src/ladybug/infer/__main__.py` | 7 |
| `src/ladybug/infer/cli.py` | 131 |
| `src/ladybug/infer/draw.py` | 34 |
| `src/ladybug/infer/loop.py` | 100 |
| `src/ladybug/infer/predictor.py` | 75 |
| `src/ladybug/infer/truth.py` | 32 |
| `src/ladybug/model_io/__init__.py` | 37 |
| `src/ladybug/model_io/checkpoint.py` | 118 |
| `src/ladybug/model_io/plan.py` | 42 |
| `src/ladybug/models/__init__.py` | 41 |
| `src/ladybug/models/__main__.py` | 178 |
| `src/ladybug/models/catalog.py` | 294 |
| `src/ladybug/models/registry.py` | 56 |
| `src/ladybug/models/zoo/__init__.py` | 23 |
| `src/ladybug/models/zoo/_torchvision.py` | 67 |
| `src/ladybug/models/zoo/mobilenet_v3.py` | 36 |
| `src/ladybug/models/zoo/resnet.py` | 37 |
| `src/ladybug/models/zoo/smallcnn.py` | 44 |
| `src/ladybug/models/zoo/vgg.py` | 36 |
| `src/ladybug/train/__init__.py` | 18 |
| `src/ladybug/train/__main__.py` | 16 |
| `src/ladybug/train/cli.py` | 116 |
| `src/ladybug/train/dataset.py` | 77 |
| `src/ladybug/train/env.py` | 36 |
| `src/ladybug/train/fit.py` | 107 |
| `src/ladybug/train/loops.py` | 69 |
| `src/ladybug/train/plots.py` | 47 |
| `src/ladybug/train/session.py` | 95 |
| `src/ladybug/train/transforms.py` | 43 |

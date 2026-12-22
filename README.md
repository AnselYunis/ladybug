# ladybug —— 瓢虫图像分类（10 类）

把"数据准备 → 训练与评估 → 模型包 → 推理"做成一条可复现、可追溯的流水线：
**事实只写一处（`configs/`）、产物带指纹、数据对不上就停、加东西只新增文件**。

- 数据集：Ladybird Image Dataset，10 个物种 × 250 张 = 2500 张，CC0
- 任务：10 类单标签图像分类（不是回归、不是检测）
- 主指标：宏 F1（多数类基线 0.018，随机基线 ≈0.10）
- 设计说明：[`docs/design.md`](docs/design.md)｜架构：[`docs/architecture.md`](docs/architecture.md)｜决策记录：[`docs/adr/`](docs/adr/)｜源码导读（每个文件干什么）：[`docs/src-tour.md`](docs/src-tour.md)

---

## 1. 数据（不进 Git）

| 项目 | 内容 |
| --- | --- |
| 来源 | iNaturalist 观察记录整理发布（作者 Riolan Pratama、David Thimotius Rarung） |
| 许可 | **CC0 1.0**（公共领域，可商用、可再分发） |
| 获取 | 公开下载，无需登录：<https://www.kaggle.com/datasets/riolanpratama/coccinellidae-species-image-dataset-10-species>（Kaggle / 和鲸社区镜像均可） |
| 解压后 | `Dataset/<物种>/<物种>_<Closeup\|Far\|Sketch>/*.jpg\|png` |
| 校验 | `metadata.csv` 的 sha256 = `465222c5c0992414969ed7d7c08d6d79a68a0535320be46a20883d6fda36f0a8`；逐文件校验和见 `data/raw/SHA256SUMS`（2502 行，自身 sha256 = `afc3d398840f03d350f2e59119fcde23db19e6ff7b03d9c8ca24510cae1b7117`） |

放到项目里：

```
data/raw/
├── Dataset/            # 2500 张，10 个物种目录
├── metadata.csv        # 每张图的 filename / relative_path / species / image_type
├── README.md           # 数据卡（来源、许可、作者、类别表）
└── SHA256SUMS          # 2500 行逐文件 sha256（sha256sum -c SHA256SUMS 可校验）
```

数据体检报告见根目录 `dataset_report.md`（尺寸分布、重复图、坏图、类别均衡）。

## 2. 安装（一条命令）

需要 Python 3.12（见 `.python-version`）与 [uv](https://docs.astral.sh/uv/)。

```bash
uv sync
```

依赖锁在 `uv.lock`：torch / torchvision / numpy / pandas / pillow / pyyaml / scikit-learn / matplotlib / opencv-python；
开发依赖（pytest、ruff）在 `dev` 组。没有 GPU 也能跑完全流程（用小模型 + 冻结主干）。

## 3. 四条命令（从零到 predict）

```bash
# ① 准备数据：扫描 → 检查 → 划分 → 统计训练集均值方差
uv run ladybug prepare ladybug

# ② 训练（先用从零小 CNN 确认链路通，再上预训练模型）
uv run ladybug train --model smallcnn --epochs 30 --device auto
uv run ladybug train --model resnet18 --epochs 15 --freeze      # CPU 上冻结主干

# ③ 评估（val 上挑模型，test 只做最终评估）
uv run ladybug evaluate --split val
uv run ladybug evaluate --split test --final

# ④ 推理（单张图 / 整个文件夹）
uv run ladybug predict --source data/raw/Dataset/Calvia\ quatuordecimguttata
```

### 本机实测输出（CPU，Windows 11 / Python 3.12；只训练 1 轮，只证明链路通）

`prepare`（2500 张逐张解码算哈希，约 22 秒）：

```
原始快照 3b074b3ffd3d：共 2500 张 | Calvia quatuordecimguttata=250 …
按 exclude 清单剔除 3 行 → 快照 c14c577ea9f2
数据检查 [before_split] · 2497 行：通过 5，警告 1（min_short_side 17 张 <64px），失败 0
train：共 1748 张 | val：共 374 张 | test：共 375 张
均值 [0.549593, 0.549672, 0.424751]  标准差 [0.246766, 0.239104, 0.271185] → data/processed/ladybug/
```

`train`（小 CNN 20 秒/轮；ResNet-18 冻结主干 44 秒/轮）：

```
设备 cpu | 模型 smallcnn：SmallCNN（2026），从零训练 | lr 0.001 | batch 32 | 输入 3×96² | 归一化 dataset
参数量 316,970（全部要训练）
epoch   1/1 | train 2.2076 / 0.1934 | val 2.1243 / 0.2353 | 19.9s  ★ 保存 best.pt
最好验证准确率 0.2353（第 1 轮），模型包 runs/train/20261217-175506_ladybug_smallcnn/best.pt
```

`evaluate`（val 挑模型；test 要加 `--final`）：

```
val 准确率 0.2353 | macro-F1 0.1674
报告：runs/eval/20261217-175550_ladybug_smallcnn/report.md（JSON 在同目录 report.json）
```

`compare`（两次 test 最终评估之后）：

```
   model  n_params  test_acc  test_macro_f1  images_per_s  best_epoch     snapshot                              train_run
resnet18  11181642   0.17867        0.16471          53.4           1 a56f94714dab train_20261217-175956_ladybug_resnet18
smallcnn    316970   0.22133        0.15891         183.6           1 a56f94714dab train_20261217-175506_ladybug_smallcnn
宏 F1 最高的是 resnet18（0.1647 …）；最快的是 smallcnn（183.6 张/秒）
```

`predict`（指到物种目录，会连子文件夹一起读）：

```
文件夹共 250 张图片: data\raw\Dataset\Calvia quatuordecimguttata
共处理 250 帧，各类数量：{'Exochomus quadripustulatus': 94, …}
按快照核对 · test：5/37 正确（13.51%）
```

> 上面几段是**只训 1 轮**的输出，宏 F1 0.15～0.17，只比随机（≈0.10）好一点——1 轮本来就该这样。
> 它的用途是证明"链路通、产物在、报告可查"，不是效果。
> 判断模型好不好，看 `runs/compare/*/compare.md` 里"比多数类基线（0.018）高多少"。

**真正用来出结论的数（3 个模型各 10 轮，同一快照 `a56f94714dab`、同一切分）**，
完整表格见 `reports/compare_10epoch.md`：

| 模型 | 参数量 | test 准确率 | test 宏 F1 | 张/秒 | 训练耗时 |
| --- | ---: | ---: | ---: | ---: | ---: |
| `resnet18`（ImageNet 预训练） | 11,181,642 | 0.9413 | **0.9414** | 18.3 | 31 分 48 秒 |
| `mobilenet_v3_small`（预训练） | 1,528,106 | 0.8347 | 0.8357 | 55.2 | 15 分 44 秒 |
| `smallcnn`（从零训练） | 316,970 | 0.5867 | 0.5738 | 63.8 | 3 分 21 秒 |

**结论**：预训练带来的 0.36 宏 F1（0.57 → 0.94）远大于"参数量"带来的收益；
smallcnn 参数量只有 resnet18 的 1/35，速度却只快 3.5 倍——因为瓶颈在 224² 与 96² 的输入尺寸，不在参数量。

## 4. 还常用的命令

```bash
uv run ladybug data list                 # 有哪些数据集（只读配置，秒回）
uv run ladybug data checks               # 已注册的组织形式 / 划分方法 / 检查项及参数
uv run ladybug data inspect ladybug      # 只扫描 + 检查，不写产物（审核用）
uv run ladybug models                    # 模型清单（启用/停用、输入规格、推荐超参）
uv run ladybug models verify             # 清单与代码是否一致（真的造一遍、跑前向）
uv run ladybug compare                   # 把最终评估汇总成对比表 + 结论
uv run ladybug evaluate --ckpt runs/train/<目录>/best.pt --split val    # 指定模型包
```

## 5. 目录

```
.
├── pyproject.toml  uv.lock  .python-version
├── README.md  CONTRIBUTING.md  dataset_report.md
├── configs/
│   ├── datasets.yaml          # 数据集：root / 类别表 / 组织形式 / 划分 / 检查项 / 剔除清单
│   └── models.yaml            # 模型清单：启用、输入规格、推荐超参
├── src/ladybug/
│   ├── cli.py                 # 统一入口：prepare / train / evaluate / compare / predict / data / models
│   ├── common/                # 基础层：paths、logger、yaml_io、schema、registry、run_dir、perf、text
│   ├── data/                  # layouts/ checks/ splitters/ snapshot/ artifacts/ stats/ pipeline
│   ├── models/                # registry、catalog、zoo/（一个家族一个文件）
│   ├── model_io/              # 模型包读写 + 预处理方案
│   ├── train/                 # dataset、transforms、session、loops、fit、plots
│   ├── evaluate/              # metrics、report、compare
│   ├── infer/                 # predictor、loop、draw、truth
│   └── frame_source/          # 单图/文件夹/视频/摄像头 → 统一的 Frame（可整体拷走）
├── tests/{unit,e2e}/          # 单元测试不读真实数据；e2e 用现造的迷你数据集
├── docs/                      # design.md、architecture.md、adr/、team.md、self-assessment.md
├── scripts/quality.py         # 一条命令的质量门
├── data/{raw,processed}/      # 不进 Git
├── runs/                      # 训练/评估/推理/对比的产物，不进 Git
└── reports/                   # 交给老师看的成品
```

## 6. 质量门（一条命令）

```bash
uv run python scripts/quality.py          # ruff check → ruff format --check → pytest
uv run python scripts/quality.py --fast   # 跳过 e2e，几秒钟
```

最后一行是 `质量门：全绿` 才算完成。测试的规矩：单元测试用现造的 16×16 小图（不读 `data/`），
e2e 用 tmp 目录里现造的 3 类小数据集跑 `prepare → 训练 1 轮 → evaluate → predict`。

## 7. 复用声明

按任务书要求逐项写明来源与本组改动。

**复用的来源**：课程项目 `steel.defect`（分支 `refactor/plugin-arch`）的工程骨架——
注册表与配置、"快照 + 指纹"、"模型包记住数据"三件事的结构与实现思路。
数据、类别表、检查项参数、模型选择、评估结论**全部是本组自己的**，来自全新的数据集（瓢虫，非 NEU-CLS / 非脑 PET）。

| 复用的部分 | 本组改了什么 |
| --- | --- |
| `common/`（paths / logger / yaml_io / schema / registry / run_dir / perf） | 项目名与根目录标记改为 `ladybug` / `ladybug.workspace`；**运行目录名加入数据集与模型**（原为纯时间戳，复盘问题之一） |
| `data/`（layouts / checks / splitters / snapshot / artifacts / pipeline / stats） | 接入新数据集（`class_folders` 两层目录、类别取第一级）；**新增检查项 `min_short_side`**（尺寸不统一的数据集不能用"等于固定尺寸"的检查）；剔除清单填了 3 条真实重复图 |
| `models/`（registry / catalog / zoo） | 家族裁剪为 4 个（`smallcnn` / `resnet` / `mobilenet_v3` / `vgg`，共 8 个模型），**新增从零训练的小 CNN `smallcnn`**；输入规格改为 3 通道 96/224 |
| `model_io/`（原 `train/checkpoint.py` + `train/preprocess.py`） | **拆出独立模块**，评估/推理只依赖它而不直接依赖训练脚本；格式版本重置为 1；`find_latest_checkpoint` 支持按数据集筛选 |
| `train/`（dataset / transforms / session / loops / fit / plots） | 沿用结构与思路；模型、数据、超参全部由配置驱动 |
| `evaluate/`（metrics / compare） | **新增 `report.py`：`report.json` + `report.md`**（原只有 txt/csv/png）；对比表增加 Markdown 与"结论"段落；test 评估增加 `--final` 闸门 |
| `infer/` + `frame_source/` | `predictions.csv` 增加 `source` 列（完整路径）；`frame_source` 保持独立、可整体拷走 |
| `tests/`、`docs/` | 全部重写：新数据集的单元测试（9 个检查项、4 种组织形式、预处理方案、配置校验）、e2e 冒烟、设计/架构/ADR/分工/自评 |

**"改坏它、看它变红"的实验**（复用代码必须做过，见 `docs/self-assessment.md` §10）：
删掉类别表里的一个物种 → `prepare` 立刻报 `class_known` 错误并列图；
改一张测试图的字节 → `evaluate` 在读图时报"内容与快照不一致"，不产出任何数字。

**没有复用**：GUI（`gui/`）与课程数据的任何代码分支都没有带过来；旧版脚本式入口
（`train_v2.py` 之类）不复存在，根目录只有 `cli.py` 一个入口。

## 8. 已知限制

- `evaluate` / `infer` 仍 import `train.dataset`、`train.transforms`（见 `docs/adr/0003`，扩展项 X2 未认领）。
- 没有实验追踪（MLflow / TensorBoard），只有"一次运行一个目录 + CSV/YAML"。
- 没有做 Grad-CAM 与跨域（Closeup→Far/Sketch）专门评估，这两项写在下一步。
- `Sketch` 只有 50 张/类，按类型看的指标波动大。
- 首次 `uv sync` 需要联网下载 torch；离线环境请提前准备 wheel 缓存。

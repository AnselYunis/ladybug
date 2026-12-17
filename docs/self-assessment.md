# 自评表（self-assessment.md）

评分规则里，每一项证据都要写清三件事：**文件路径、验证命令、预期输出**。
下表按基础线的九个模块逐条列。所有命令都在项目根目录执行，前提前面第 0 节。

> 说明：本表写的是"该怎么验"，不是"分数"。数字（行数、文件数）在提交前用命令复核一遍再改。

---

## 0. 环境与数据前提

```bash
uv sync                                    # 一条命令装好（依赖锁在 uv.lock）
uv run ladybug --help                      # 看到 prepare / train / evaluate / compare / predict
uv run ladybug data list                   # 看到 1 个数据集：ladybug，10 类
```

数据不进 Git：`data/raw/` 下应有 `Dataset/`（2500 张）、`README.md`（来源与许可）、`SHA256SUMS`（逐文件校验和）。
校验：`cd data/raw && sha256sum -c SHA256SUMS`（Windows：`Get-FileHash` 逐条比对，或用 Git Bash）。

### 0.1 本机实测记录（提交前最后一次跑）

| 项目 | 结果 |
| --- | --- |
| 环境 | Windows 11 / Python 3.12.16 / torch 2.15.0 / torchvision 0.29.2（CPU，无 GPU） |
| `uv sync` | 63 个包，全部装好 |
| `uv run ladybug data list` | `ladybug  10 类  class_folders  stratified` |
| `uv run ladybug data checks` | 组织形式 4 个、划分方法 2 个、检查项 9 个 |
| `uv run ladybug models` / `verify` | 8 个模型全部启用；全部通过（真的造一遍、跑前向） |
| `uv run ladybug data prepare ladybug` | 2500 → 剔除 3 → 2497 张；train 1748 / val 374 / test 375；约 22 秒 |
| `uv run ladybug train --model smallcnn --epochs 1` | 20 秒/轮，val 准确率 0.2353，模型包 1.2 MB |
| `uv run ladybug train --model resnet18 --epochs 1 --pretrained --freeze` | 44 秒/轮，ImageNet 权重加载成功，可训练参数 5,130 |
| `uv run ladybug evaluate --split val` | 准确率 0.2353 / 宏 F1 0.1674，报告 6 个产物齐全 |
| `uv run ladybug evaluate --split test --final` | 两个模型各一次；不加 `--final` 被拒绝（退出码 2） |
| `uv run ladybug compare` | 2 个模型入表，结论段落自动生成 |
| `uv run ladybug predict --source <物种目录>` | 递归读 250 张，2 秒，`predictions.csv` 带真实类别与所属的份 |
| `uv run python scripts/quality.py` | ruff check 通过、format 通过、pytest **39 passed**，最后一行 `质量门：全绿` |

> 说明：1 轮训练只用来证明链路通，宏 F1 0.15～0.17（随机基线约 0.10）不代表最终效果；
> 交正式结果前至少训 30 轮，并把 `runs/compare/*/compare.md` 一起提交。

---

## 1. M1 问题定义与架构设计（10 分）

| 要求 | 证据文件 | 验证命令 | 预期输出 |
| --- | --- | --- | --- |
| 场景：谁、何时、做什么决定、哪种错分更贵、≥3 条"不做什么" | `docs/design.md` §1 | 打开文件 | 有"罕见种误判更贵"的结论；五条"这次不做什么" |
| 数据集说明：来源、许可、获取方式、类别表与数量、已知风险 | `docs/design.md` §2、`data/raw/README.md` | `uv run ladybug data list` | `ladybug  10  类  class_folders  stratified` |
| 主指标及理由 + 朴素基线 | `docs/design.md` §3 | 打开文件 | 宏 F1 为主指标；多数类基线 准确率 0.100 / 宏 F1 0.018 |
| 架构图：分层、依赖方向、产物契约 | `docs/architecture.md` §1–§2、§4 | `grep -rn "ladybug\.\(data\|models\|train\|evaluate\|infer\)" src/ladybug/common/` | 空（基础层不 import 业务包） |
| ≥3 条 ADR，含一条"故意不抽象" | `docs/adr/0001…0004` | `ls docs/adr` | 4 个文件；0003 标题里就有"故意没有抽象" |

**答辩自查**：随机指 `checks/split.py` 的 `split_leakage` → 它在"能力层 · 数据检查"，被 `data/pipeline.py` 调用，
改它的严重级别只影响 `configs/datasets.yaml` 里那一行配置或该文件本身。

## 2. M2 仓库骨架与分层（5 分）

| 要求 | 证据文件 | 验证命令 | 预期输出 |
| --- | --- | --- | --- |
| src 布局的可安装包、依赖锁定、Python 版本固定 | `pyproject.toml`、`uv.lock`、`.python-version` | `uv sync` | `Installed 1 package` 之类的成功结尾，`uv run python -c "import ladybug; print(ladybug.__version__)"` → `0.1.0` |
| 按职责分包、基础包不导入业务包、无循环依赖 | `src/ladybug/*` | 上面那条 `grep` | 空 |
| 统一入口，根目录不堆脚本 | `src/ladybug/cli.py` | `ls *.py` | 根目录没有 `.py` 脚本（只有 `scripts/quality.py`） |
| `.gitignore` 排除数据与产物；README 写清从零到 predict 的每条命令 | `.gitignore`、`README.md` | `git status --short` | 不出现 `data/raw/`、`runs/` 下的文件 |

## 3. M3 配置与校验（5 分）

| 要求 | 证据文件 | 验证命令 | 预期输出 |
| --- | --- | --- | --- |
| 数据集配置与模型清单都在配置里，代码里没有数据集名/路径/类别表 | `configs/datasets.yaml`、`configs/models.yaml` | `grep -rn "Calvia\|data/raw" src/ladybug --include=*.py` | 只命中注释/文档字符串，没有可执行代码 |
| 读取即校验，格式"文件 › 字段: 原因" | `src/ladybug/common/schema.py`、`tests/unit/test_config.py` | `uv run pytest tests/unit/test_config.py -q` | 8 passed |
| 每次运行把生效配置与指纹写进产物 | `src/ladybug/train/cli.py`（`settings.yaml`）、`data/artifacts.py`（`snapshot.yaml`） | `cat runs/train/<最近>/settings.yaml` | 含 `model / dataset / epochs / lr_used / plan` |

## 4. M4 数据流水线（10 分）

| 要求 | 证据文件 | 验证命令 | 预期输出 |
| --- | --- | --- | --- |
| 标准表契约 `path/class_name/label`（+可选 `source_split`） | `src/ladybug/data/table.py` | `head -3 data/processed/ladybug/index.csv` | 列含 `path,class_name,label,content_hash,split` |
| 支持两种以上组织形式 | `data/layouts/builtin.py`（4 种） | `uv run ladybug data checks` | 组织形式列出 4 个：`filename_prefix/class_folders/split_folders/csv_index` |
| ≥4 项检查，注册在注册表，按配置聚合，统一报告，只报不删 | `data/checks/*`（9 项）、`configs/datasets.yaml` | `uv run ladybug data checks` | 检查项 9 个，标出 `requires_split` |
| ≥2 种划分方式，种子固定；均值方差只用训练集 | `data/splitters.py`、`data/stats.py`、`pipeline.py:78` | `uv run ladybug prepare ladybug` | 日志出现 `均值 [...] 标准差 [...]`；`snapshot.yaml` 里 `normalize.from_split: train` |
| 快照：内容哈希 + 表指纹，读图前核对；产物按数据集分目录 | `data/snapshot.py`、`data/artifacts.py` | 见破坏实验 B | 改一张图 → 读图时报"内容和快照记录的不一致" |
| 剔除走 exclude 并写明原因 | `configs/datasets.yaml` 的 `exclude`（3 条）、`data/processed/ladybug/dropped.csv` | `cat data/processed/ladybug/dropped.csv` | 3 行，`reason` 列写明"md5 一致" |

## 5. M5 模型清单与训练（10 分）

| 要求 | 证据文件 | 验证命令 | 预期输出 |
| --- | --- | --- | --- |
| ≥3 个模型：1 个从零小 CNN + ≥1 个 ImageNet 预训练，同数据同切分 | `configs/models.yaml`（8 个模型）、`models/zoo/smallcnn.py` | `uv run ladybug models` | `smallcnn`（norm=dataset）+ `resnet18/34/50`、`mobilenet_v3_*`、`vgg11/16`（norm=imagenet） |
| 注册表 + 清单；加模型只新增文件与配置；停用只改配置 | `models/registry.py`、`models/catalog.py` | `uv run ladybug models verify` | 每个模型"清单与代码一致"（真的造一遍、跑前向） |
| 输入规格由清单声明，训练代码里没有"如果是 VGG" | `model_io/plan.py` | `grep -rn "224\|imagenet" src/ladybug/train/*.py` | 只有注释；没有硬编码尺寸/均值 |
| 预处理方案 = 模型声明 × 数据统计，训练/评估/推理共用 | `model_io/plan.py`、`train/session.py`、`evaluate/run.py`、`infer/predictor.py` | `uv run pytest tests/unit/test_plan.py -q` | 5 passed |
| 训练的准备/循环/入口分开；早停与最优保存；种子固定 | `train/session.py`、`train/fit.py`、`train/loops.py`、`train/cli.py` | `uv run ladybug train --model smallcnn --epochs 1 --device cpu` | 产物目录里 `best.pt`、`metrics.csv`、`curves.png`、`summary.yaml` |
| 每次运行独立目录，曲线由代码生成 | `common/run_dir.py`、`train/plots.py` | `ls runs/train/` | 目录名形如 `20261215-101500_ladybug_smallcnn`，`curves.png` 非空 |

## 6. M6 模型包与评估（5 分）

| 要求 | 证据文件 | 验证命令 | 预期输出 |
| --- | --- | --- | --- |
| 模型包含权重/模型名/参数/预处理方案/类别表/快照指纹/格式版本 | `model_io/checkpoint.py` | `python -c "import torch;c=torch.load('runs/train/<最近>/best.pt',weights_only=True);print(sorted(c))"` | `['data','format','meta','model_name','model_options','plan','state_dict']` |
| 评估只认模型包；先核对指纹，对不上就停 | `evaluate/cli.py`、`model_io/checkpoint.py:check_same_data` | 见破坏实验 B | 退出码 1，日志"数据变了…"，不出数字 |
| 指标齐全；报告 JSON+MD 由代码生成；测试集只用一次 | `evaluate/metrics.py`、`evaluate/report.py`、`evaluate/cli.py:--final` | `uv run ladybug evaluate --split val` 然后 `uv run ladybug evaluate --split test` | 第二条被拒绝：要求加 `--final` |
| 多模型对比表 + 结论（哪个好、代价） | `evaluate/compare.py` | `uv run ladybug compare` | `runs/compare/<最近>/compare.md`，含"宏 F1 最高的是…最快的是…" |

## 7. M7 推理入口（5 分）

| 要求 | 证据文件 | 验证命令 | 预期输出 |
| --- | --- | --- | --- |
| 支持单张图与文件夹；预处理与类别表从模型包读 | `infer/cli.py`、`infer/predictor.py`、`frame_source/sources/image.py` | `uv run ladybug predict --source data/raw/Dataset/Coccinella\ septempunctata` | `predictions.csv`，每行有 `pred/name/prob` |
| 输入校验：坏图、空目录、尺寸/通道不符有清楚报错或逐张记录 | `frame_source/sources/image.py`、`frame_source/core/base.py` | 见破坏实验 C | 坏图警告并跳过；空目录报"文件夹里没有图片" |
| `predictions.csv`（路径、预测、概率），能查到真实类别时一并给出 | `infer/loop.py` | `head -2 runs/predict/<最近>/predictions.csv` | 列含 `source,filename,pred,name,prob,true,split` |

## 8. M8 测试与质量门（5 分）

| 要求 | 证据文件 | 验证命令 | 预期输出 |
| --- | --- | --- | --- |
| 一条命令的质量门（lint、格式、pytest） | `scripts/quality.py`、`pyproject.toml` | `uv run python scripts/quality.py` | 最后一行 `质量门：全绿` |
| 单元测试用现造的小图，不读真实数据、不需要 GPU | `tests/conftest.py`、`tests/unit/*` | `uv run pytest -m "not e2e" -q` | 38 passed（9 项检查、4 种组织形式、5 条预处理方案、8 条配置校验都在里面），`data/` 不存在也能跑 |
| 一条 e2e 冒烟：prepare → 训练 1 轮 → evaluate → predict | `tests/e2e/test_smoke.py` | `uv run pytest -m e2e -q` | 1 passed（CPU，约 10 秒：30 张小图、1 轮） |
| ≥2 次破坏实验，记进自评表 | 本文件 §10 | 见 §10 | 两次都真的变红 |

## 9. M9 团队协作（5 分）

| 要求 | 证据文件 | 验证命令 | 预期输出 |
| --- | --- | --- | --- |
| 分工表；每人在 Git 历史里有有效提交 | `docs/team.md` | `git shortlog -sne` | 每人 ≥1 条提交 |
| 功能分支 + PR；每个基础模块一次评审留痕 | `docs/team.md` §4、Git 平台记录 | `git log --merges --oneline` | 至少 4 次合并 |
| CONTRIBUTING/AGENTS：分层规则、命名、怎么加模型/检查/数据集、完成的定义 | `CONTRIBUTING.md` | 打开文件 | 有"加一个模型要动 2 处"的清单 |

---

## 10. 破坏实验（两次，都真的变红）

**实验 A：把类别表改坏 —— 配置校验与数据检查要接住**

```bash
# 1. 备份
cp configs/datasets.yaml configs/datasets.yaml.bak
# 2. 删掉最后一个物种（Psyllobora vigintimaculata）
#    用编辑器删掉 classes 列表的最后一行
uv run ladybug prepare ladybug
```

预期：退出码 1，日志里出现
`class_known` 的错误，说清"250 张图的类别（Psyllobora vigintimaculata）不在 classes 里"，
并列出涉及的路径；`data/processed/ladybug/` 里的旧产物**原样不动**（写入是原子的）。
恢复：`mv configs/datasets.yaml.bak configs/datasets.yaml`，再 `prepare` 一次通过。

**实验 B：改一张测试图 —— 指纹核对要拒绝出数字**

```bash
uv run ladybug prepare ladybug
uv run ladybug evaluate --split val            # 先确认能出数字
# 把 test 里任意一张图内容改掉（哪怕只是重存一次 jpg）
uv run ladybug evaluate --split val
```

预期：评估在读图时失败，日志出现"…的内容和快照 … 记录的不一致（快照之后被改过），请重新扫描"，
**不产出 `report.json`**。恢复：`uv run ladybug prepare ladybug`（重新算哈希），数字应该与改图前一致。

> 为什么不是"指纹变了但照样出数字"：`Snapshot.open_image` 每次读图都先用文件字节重算内容哈希，
> 和快照里记的比；不一致就抛 `SnapshotIntegrityError`。这是"数据对不上就停"的最后一道守卫。

**实验 C（顺带）：坏图与空目录**

```bash
mkdir -p /tmp/empty_dir
uv run ladybug predict --source /tmp/empty_dir          # 预期：报"文件夹里没有图片"，退出码 1
printf 'not an image' > /tmp/bad.jpg
uv run ladybug predict --source /tmp/bad.jpg            # 预期：报"无法解码图片"，退出码 1
```

---

## 11. 扩展项声明

**本组暂不认领扩展项。** 原因写在 `docs/adr/0003`：先把基础线的九件事做扎实
（尤其是"数据对不上就停"和"报告可追溯"），扩展项留到答辩前按答辩反馈再挑。

如果后续认领，优先顺序（按本项目的实际缺口）：

1. **X2（评估/推理不依赖训练包）**：把 `dataset/transforms/loops` 抽到中性 `vision/` 包，已有代价分析。
2. **跨域评估（Closeup → Far/Sketch）**：本数据集最值得做的一件事，目前只按随机划分看总体指标。
3. **Grad-CAM**：验证"模型是不是在靠背景分类"，对应设计文档里点出的背景捷径风险。

---

## 12. 已知不足（写在这里，不装作没有）

- `evaluate` / `infer` 仍依赖 `train` 包（ADR-0003）；X2 不认领。
- 没有实验追踪；对比只能靠 `runs/compare/`。
- e2e 只跑 1 轮，验证的是链路通，**不能**用它说明模型效果。
- `Sketch` 只有 50 张/类，按类型看指标时波动大，结论只能当趋势。
- 环境要求 `uv sync` 能联网（首次装 torch）；离线机器需要提前准备 wheel 缓存。

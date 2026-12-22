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
| `uv run python scripts/quality.py` | ruff check 通过、format 通过、pytest **40 passed**，最后一行 `质量门：全绿` |

**三个模型 × 10 轮（2026-12-22 补跑，真正用来出结论的数）**

| 命令 | 训练耗时 | 最好 val 准确率 | test 准确率 / 宏 F1 |
| --- | ---: | ---: | --- |
| `train --model smallcnn --epochs 10` | 3 分 21 秒 | 0.5802（第 10 轮） | 0.5867 / 0.5738 |
| `train --model resnet18 --epochs 10 --pretrained` | 31 分 48 秒 | 0.9438（第 10 轮） | 0.9413 / **0.9414** |
| `train --model mobilenet_v3_small --epochs 10 --pretrained` | 15 分 44 秒 | 0.8636（第 9 轮） | 0.8347 / 0.8357 |

同一份快照 `a56f94714dab`、同一切分（train 1748 / val 374 / test 375）；
对比表由 `uv run ladybug compare` 生成 → `reports/compare_10epoch.md`（`runs/compare/20261222-162322/compare.md` 的副本）。

> 说明：1 轮那两条记录保留着，用来说明"链路通"；**结论只用上面 3 个模型 × 10 轮的数**。
> 宏 F1 从 smallcnn 0.5738 到 resnet18 0.9414，差距来自"是否用 ImageNet 预训练"，
> 不是来自参数量（详见下面 M5 一节）。30 轮的正式结果留到答辩前，如果时间允许再跑。

---

## 0.2 分工与自评分总表（第十组）

| 模块 | 分值 | 负责人 | 自评分 |
| --- | ---: | --- | ---: |
| M1 问题定义与架构设计 | 10 | 任建宇 | 10 |
| M2 仓库骨架与分层 | 5 | 任建宇 | 5 |
| M3 配置与校验 | 5 | 李佳衡 | 5 |
| M4 数据流水线 | 10 | 李佳衡 | 10 |
| M5 模型清单与训练 | 10 | 梁展豪 | 10 |
| M6 模型包与评估 | 5 | 田浩然 | 5 |
| M7 推理入口 | 5 | 田浩然 | 5 |
| M8 测试与质量门 | 5 | 安庭漳 | 5 |
| M9 团队协作 | 5 | 安庭漳 | 5 |
| **合计** | **60** | — | **60** |

每人负责的模块分值：任建宇 15、李佳衡 15、梁展豪 10、田浩然 10、安庭漳 10；
组内最终得分按 **60 ÷ 5 = 12 分/人** 均分（见 `docs/team.md`）。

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
| ≥3 个模型：1 个从零小 CNN + ≥1 个 ImageNet 预训练，同数据同切分 | `configs/models.yaml`（8 个模型）、`models/zoo/smallcnn.py`、`reports/compare_10epoch.md` | `uv run ladybug models` 看清单；`uv run ladybug compare` 看对比 | 清单里 8 个（`smallcnn` norm=dataset；`resnet18/34/50`、`mobilenet_v3_*`、`vgg11/16` norm=imagenet）；**真跑过 3 个 × 10 轮**：宏 F1 resnet18 0.9414 / mobilenet_v3_small 0.8357 / smallcnn 0.5738 |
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

## 10. 破坏实验（三次，下面是 2026-12-22 的实测输出，不是"预期"）

### 实验 A：把类别表改坏 —— `class_known` 变红，旧产物原样不动

**改坏了什么**：`configs/datasets.yaml` 的 `classes` 删掉最后一行 `- Tytthaspis sedecimpunctata`（10 类 → 9 类）。

```bash
cp configs/datasets.yaml configs/datasets.yaml.bak
# 删掉 classes 的最后一行
uv run ladybug data prepare ladybug
```

**实测输出**（2026-12-22 15:27，退出码 1）：

```
ladybug / class_folders：250 个文件的类别不在 classes 里，label 记为 -1，交给 class_known 检查
原始快照 de6eb2e400ef：共 2250 张 | Calvia quatuordecimguttata=250  …  Psyllobora vigintimaculata=250
  检查项             结果       耗时  备注
  image_readable     ✓ 通过  3.33 秒
  class_known        ✗ 失败   529 µs
  duplicate_content  ✓ 通过   633 µs
  class_balance      ✓ 通过   998 µs
  min_short_side     ! 警告   979 µs
  image_mode         ✓ 通过   646 µs
  [错误] class_known: 250 张图的类别（Tytthaspis sedecimpunctata）不在 classes 里：
         Tytthaspis sedecimpunctata/Tytthaspis sedecimpunctata_Closeup/Tytthaspis Sedecimpunctata_101.jpg、… 等 250 个
```

| 观测项 | 实测结果 |
| --- | --- |
| 哪条检查变红 | **`class_known`（✗ 失败）**，其余 5 项通过/警告 |
| 产物有没有被写坏 | **没有**：`snapshot.yaml` 的 sha256 前 16 位在破坏前后都是 `2367DC079723AD36`（写入是原子的） |
| 错误信息够不够用 | 够：说了**多少张**（250）、**哪个类别**、**列了路径**、给了 `等 250 个` |
| 恢复 | 还原配置再跑 → 退出码 0，快照仍是 `a56f94714dab`，与破坏前完全一致 |

### 实验 B：改一张验证图 —— `SnapshotIntegrityError`，拒绝出数字

**改坏了什么**：把 val 里的 `Calvia quatuordecimguttata/Calvia quatuordecimguttata_Closeup/Calvia Quatuordecimguttata_109.jpg`
用 PIL 重存一遍（8,029 B → 11,018 B，肉眼几乎看不出差别）。
内容哈希前 16 位：`c0e121cb95b0f67a` → `ab31524756e21565`。

```bash
uv run ladybug evaluate --split val --ckpt runs/train/20261217-175506_ladybug_smallcnn/best.pt
```

**实测输出**（退出码 1）：

```
  File "src/ladybug/train/dataset.py", line 52, in __getitem__
    image = to_model_image(self.snap.open_image(self.paths[i]), self.plan)  # 读图走快照：先核对再解码
  File "src/ladybug/data/snapshot.py", line 66, in read_bytes
    raise SnapshotIntegrityError(
ladybug.data.snapshot.SnapshotIntegrityError: Calvia quatuordecimguttata/Calvia quatuordecimguttata_Closeup/Calvia Quatuordecimguttata_109.jpg 的内容和快照 a56f94714dab 记录的不一致（快照之后被改过），请重新扫描
```

| 观测项 | 实测结果 |
| --- | --- |
| 哪道守卫拦住 | `Snapshot.read_bytes`（`data/snapshot.py:61-66`），每次读图都用文件字节重算哈希 |
| 有没有出数字 | **没有**：失败的运行目录 `runs/eval/20261222-152610_ladybug_smallcnn` 是**空目录**；成功的 `20261222-152545_ladybug_smallcnn` 有 6 个文件（`report.json`、`report.md`、`permissions.csv`…） |
| 恢复 | 按字节还原图片，sha256 回到 `c0e121cb95b0f67a`，再评估 → 准确率 0.2353 / 宏 F1 0.1674，与改图前一致 |

> 为什么不是"指纹变了但照样出数字"：`Snapshot.open_image` 每次读图都先用文件字节重算内容哈希，
> 和快照里记的比；不一致就抛 `SnapshotIntegrityError`。这是"数据对不上就停"的最后一道守卫。

### 实验 C（顺带）：坏输入

```bash
uv run ladybug predict --source <空目录>
uv run ladybug predict --source <内容是 "not an image" 的假 .jpg>
```

**实测输出**（都是退出码 1）：

```
ladybug.frame_source.core.base.SourceOpenError: 文件夹（含子文件夹）里没有图片: .dsh-empty
  （支持的扩展名: ['.bmp', '.jpeg', '.jpg', '.png', '.tif', '.tiff', '.webp']）

ladybug.frame_source.core.base.SourceOpenError: 无法解码图片（文件损坏或格式不支持）: .dsh-bad.jpg
```

> 复现要点：实验 A 改的是**配置**，实验 B 改的是**数据字节**，两者都在"读之前"被拦住。
> 这两条也是 `docs/adr/0003` 说的"故意不做抽象"的底气——校验放在数据入口，而不是分散在各处。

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

---

## 13. 复用声明（来源 | 复用了什么 | 本组改了什么）

**复用的来源**：课程项目 `steel.defect`（分支 `refactor/plugin-arch`）的工程骨架——
注册表与配置、"快照 + 指纹"、"模型包记住数据"三件事的结构与实现思路。
数据、类别表、检查项参数、模型选择、评估结论**全部是本组自己的**，来自全新的数据集
（瓢虫 10 类，非 NEU-CLS、非脑 PET）。**没有复用**：GUI（`gui/`）与课程数据的任何代码分支；
旧版脚本式入口（`train_v2.py` 之类）不复存在，根目录只有 `cli.py` 一个入口。

| 来源 | 复用了什么 | 本组改了什么 |
| --- | --- | --- |
| `steel.defect` · `common/` | paths / logger / yaml_io / schema / registry / run_dir / perf 的结构 | 项目名与根目录标记改为 `ladybug` / `ladybug.workspace`；**运行目录名加入数据集与模型**（原为纯时间戳，复盘问题之一） |
| `steel.defect` · `data/` | layouts / checks / splitters / snapshot / artifacts / pipeline / stats | 接入新数据集（`class_folders` 两层目录，类别取第一级）；**新增检查项 `min_short_side`**（尺寸不统一的数据集不能用"等于固定尺寸"的检查）；剔除清单填了 3 条真实重复图 |
| `steel.defect` · `models/` | registry / catalog / zoo 的注册表模式 | 家族裁剪为 4 个（`smallcnn` / `resnet` / `mobilenet_v3` / `vgg`，共 8 个模型），**新增从零训练的小 CNN `smallcnn`**；输入规格改为 3 通道 96/224 |
| `steel.defect` · `train/checkpoint.py` + `preprocess.py` | 模型包与预处理方案分离的思路 | **拆出独立模块 `model_io/`**，评估/推理只依赖它而不直接依赖训练脚本；格式版本重置为 1；`find_latest_checkpoint` 支持按数据集筛选 |
| `steel.defect` · `train/` | dataset / transforms / session / loops / fit / plots 的结构 | 沿用结构与思路；模型、数据、超参全部由配置驱动 |
| `steel.defect` · `evaluate/` | metrics / compare | **新增 `report.py`：`report.json` + `report.md`**（原只有 txt/csv/png）；对比表增加 Markdown 与"结论"段落；test 评估增加 `--final` 闸门 |
| `steel.defect` · `infer/` + `frame_source/` | 统一帧源与推理入口 | `predictions.csv` 增加 `source` 列（完整路径）；`frame_source` 保持独立、可整体拷走 |
| `steel.defect` · `tests/`、`docs/` | 测试与文档的组织方式 | 全部重写：新数据集的单元测试（9 个检查项、4 种组织形式、预处理方案、配置校验）、e2e 冒烟、设计/架构/ADR/分工/自评 |

**"改坏它、看它变红"的实验**（复用代码必须做过，见 §10 的三次实测）：
删掉类别表里的一个物种 → `prepare` 立刻报 `class_known` 错误并列出 250 张图，旧产物哈希不变；
改一张验证图的字节 → `evaluate` 在读图时报"内容和快照记录的不一致"，**不产出 `report.json`**。

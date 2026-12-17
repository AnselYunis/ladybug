# 贡献指南（CONTRIBUTING.md）

给新组员和编程智能体看：照着做，改完能过质量门，评审不用来回问。

---

## 1. 分层规则（最重要，违反就不合并）

```
入口层（cli.py / 各模块 cli.py）  只解析参数、调流程层；不写业务逻辑
流程层（pipeline / fit / run / loop）只编排步骤；不实现细节
能力层（layouts / checks / splitters / snapshot / catalog / zoo / model_io / dataset / metrics …）一件事一个文件
基础层（common/）路径、日志、YAML、schema、注册表、运行目录、计时；不许出现业务名词
```

**硬性约束**：

1. 依赖只能向下。`grep -rn "ladybug\.\(data\|models\|train\|evaluate\|infer\)" src/ladybug/common/` 必须是空。
2. 代码里**不许**写数据集名、类别名、数据路径、图片尺寸、均值方差。
   这些只能来自 `configs/`，由 `plan = preprocess_plan(模型声明, 数据统计)` 算出来。
3. 一个事实只写一处。发现自己要抄第二遍，先停下来改结构。
4. 新增"可选项"时，先问：这是配置还是代码？能用配置表达的就别加参数。

---

## 2. 命名约定

| 对象 | 规则 | 例子 |
| --- | --- | --- |
| 包/模块 | 小写下划线 | `model_io/checkpoint.py` |
| 类 | PascalCase | `SnapshotDataset` |
| 函数/变量 | snake_case | `build_loaders` |
| 常量 | UPPER_SNAKE | `CKPT_FORMAT` |
| 注册名（模型/检查/划分/组织形式） | 小写字母开头，只含小写字母、数字、下划线 | `mobilenet_v3_small`、`min_short_side` |
| 运行目录 | `<时间>_<数据集>_<模型>` | `20261215-101500_ladybug_resnet18` |
| 产物文件 | 小写，固定名字 | `best.pt`、`report.md`、`predictions.csv` |

中文只出现在**注释和文档**里，不进入变量名、文件名、注册名（Windows 上路径编码踩过坑）。

---

## 3. 加一个模型（只动 2 处）

```bash
# 1) 新增文件：src/ladybug/models/zoo/<家族>.py
cat > src/ladybug/models/zoo/harlicnet.py <<'PY'
import torch.nn as nn
from ladybug.models.registry import register_model

@register_model("harlicnet")
def build_harlicnet(num_classes: int = 10) -> nn.Module:
    """HarlicNet（2026），输入 224×224 三通道"""
    return nn.Sequential(nn.Flatten(), nn.Linear(3 * 224 * 224, num_classes))
PY

# 2) 在 configs/models.yaml 里登记（enabled 必须显式写）
#    harlicnet:
#      module: harlicnet
#      enabled: true
#      defaults: {in_channels: 3, input_size: 224, norm: imagenet, lr: 1e-4, batch_size: 32}
#      models:
#        harlicnet: {enabled: true, description: "对照用"}

uv run ladybug models verify        # 清单与代码对得上（会真的造一遍、跑一次前向）
uv run ladybug train --model harlicnet --epochs 1
```

**不许做的事**：在 `train/`、`evaluate/`、`infer/` 里加 `if model_name == "harlicnet"`。
输入规格（通道、尺寸、归一化）由清单声明，训练代码读 `ModelInfo`，不读模型名。

停用一个模型：`enabled: false`，不删代码。

---

## 4. 加一项检查（只动 2–3 处）

```python
# src/ladybug/data/checks/resolution.py（照现有文件写）
from collections.abc import Iterator
from ladybug.data.checks.findings import Finding, warning
from ladybug.data.checks.registry import register_check
from ladybug.data.snapshot import Snapshot

@register_check("aspect_ratio")            # 需要 split 列时写 register_check(name, requires_split=True)
def aspect_ratio(snap: Snapshot, max_ratio: float = 3.0) -> Iterator[Finding]:
    """长宽比不超过 max_ratio（极端长条图缩放后变形严重）"""
    info = image_info(snap)                 # 复用 decode.image_info：整个数据集只解码一遍
    ...
    yield warning("…", paths=...)
```

1. 新文件放 `data/checks/`；在 `data/checks/__init__.py` 加一行 import（导入即注册）。
2. 在 `configs/datasets.yaml` 的 `checks.before_split` / `after_split` 里写一行。
3. `uv run ladybug data checks` 能看到它；`uv run pytest tests/unit/test_checks.py -q` 不红。

**规矩**：检查只产出 `Finding`（级别 + 消息 + 涉及样本），**绝不删行、不改表、不写文件**。
要剔除的样本，由人看报告后写进数据集的 `exclude`（必须带原因）。

---

## 5. 换一个数据集（只动 `configs/datasets.yaml`）

```yaml
datasets:
  <名字>:
    root: data/raw/<目录>
    channels: 3
    classes: [...]            # 顺序 = 标签编号
    layout: {method: <已注册的组织形式>, params: {...}}
    split: {method: stratified, params: {seed: 42, ratios: {train: 0.7, val: 0.15, test: 0.15}}}
    checks:
      before_split: {image_readable: {}, class_known: {}}
      after_split: {split_leakage: {}}
    exclude: {}                # 审核后再填，每条必须写原因
```

然后 `uv run ladybug data inspect <名字>` → 看报告 → `uv run ladybug prepare <名字>`。
组织形式不合适（比如类别写在文件名里）→ 换 `method`（`filename_prefix` / `class_folders` / `split_folders` / `csv_index`），
**不要**为此改流水线代码。

---

## 6. 加一种划分方式

`src/ladybug/data/splitters.py` 里：

```python
@register_splitter("group_stratified", check_params=lambda p: _check_ratios(p["ratios"]))
def group_stratified(frame: pd.DataFrame, ratios: dict[str, float], seed: int, group_column: str) -> pd.DataFrame:
    """按组分层：同一组（如同一只虫子、同一段视频）只进同一份"""
    ...
```

配置里 `split: {method: group_stratified, params: {seed: 42, ratios: {...}, group_column: group}}`。
`check_params` 负责在**读配置时**就拦住不合法的取值（比如比例之和不是 1）。

---

## 7. 完成的定义（Definition of Done）

一个模块算完成，必须同时满足：

- [ ] 代码在正确的层，依赖没有向上倒（上面第 1 节的三条都过）
- [ ] 新增的事实写进了 `configs/`，没有写死在代码里
- [ ] 至少一条测试守着关键规则，并且**故意改坏一处能让它变红**
- [ ] `uv run python scripts/quality.py` 最后一行是 `质量门：全绿`
- [ ] `docs/architecture.md` 的模块表、变更成本表已同步（新增模块/新增扩展点必须补）
- [ ] 有一个 PR，至少一位组员评审过，意见不只是 "LGTM"

---

## 8. Git 约定

- 分支：`main` 保护，只接 PR。功能分支 `feat/<模块>`、修复 `fix/<问题>`、文档 `docs/<主题>`。
- 提交信息：`<type>(<范围>): <一句话>`，例如 `feat(checks): 新增 min_short_side 检查`。
- 一个 PR 只做一件事；改到别人负责的文件，必须在 PR 里 @ 对方。
- 不要提交：`data/raw/`、`data/processed/`、`runs/`、`logs/`、`.venv/`（`.gitignore` 已经排除）。

---

## 9. 给编程智能体的规矩

1. 先读 `docs/architecture.md` 和本文件，再动手；不确定的层，看现有文件怎么放。
2. 只改必要的文件；不要顺手重排没让你动的代码、不要改无关的注释。
3. 不许在 `common/` 里 import 业务包；不许在训练/评估/推理里写模型名分支。
4. 新增配置字段要同步：dataclass 形状、`tests/unit/test_config.py`、文档里的字段表。
5. 改完必须跑 `uv run python scripts/quality.py`，并把输出贴回来；红了不许说"应该没问题"。
6. 中文注释保持简短、写"为什么"，不要复述代码在做什么。
7. 不许 `git push --force`、不许改别人的分支、不许删测试来让质量门变绿。

---

## 10. 三种常见错误（评审时先看这里）

| 现象 | 说明 | 正确做法 |
| --- | --- | --- |
| `if model_name == "vgg16": size = 224` | 输入规格被写进训练代码 | 读 `ModelInfo.input_size`，或写进 `models.yaml` |
| 检查项里 `frame.drop(...)` | 检查在删数据 | 只 yield `Finding`；剔除走 `exclude` |
| 测试里 `assert result is not None` | 断言太弱，改坏了也不会红 | 断言具体值：类别数、路径、级别、退出码 |

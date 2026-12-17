# ADR-0001：事实只写一处，读取即校验

- 状态：已采纳
- 日期：2026-12-15
- 相关：`configs/*.yaml`、`src/ladybug/common/schema.py`、`src/ladybug/common/yaml_io.py`

## 背景

steel-defect 的第一版里，类别表、图片尺寸、均值方差、学习率散落在训练脚本、数据加载、评估脚本里各写一遍。
改一个数字要改三处，忘了一处就出现"训练用 224、推理用 128"这种难查的错误。
第二版把配置抽了出来，但读取时不校验：拼错的键被静默忽略，用了默认值，跑完才发现结果不对。

## 考虑过的方案

| 方案 | 优点 | 为什么不选 |
| --- | --- | --- |
| A. 全用 Python 常量模块（`settings.py`） | 有类型检查、IDE 补全好 | 改配置要改代码、要重启；非程序员改不了；`git diff` 里和逻辑混在一起 |
| B. 用 pydantic 做配置模型 | 校验强、报错好、能嵌套 | 多一个重依赖；我们的配置只有两层，`dataclasses` + 自己写的 `parse` 已经够 |
| C. YAML + dataclass 形状 + 读取时逐字段校验（选这个） | 零额外依赖；报错能指出文件与字段；配置与代码解耦 | 校验代码要自己写、要自己测（约 230 行） |

## 决定

1. **YAML 只做人手编辑的入口**。所有"用什么"的事实——数据集根目录、类别表、通道数、组织形式、
   划分方式与比例、检查项与参数、模型是否启用、输入规格、推荐超参——只写在 `configs/` 下。
   代码里不出现数据集名、不出现类别名、不出现路径。
2. **读的时候就把能查的查完**：键名（多余/拼错都报）、类型、类别表非空且不重复、
   `layout` / `split` / `checks` 的名字必须已注册、检查项的参数必须与函数签名对得上。
   报错格式统一为 `文件 › 字段: 原因`，例如
   `configs/datasets.yaml › datasets.ladybug › channels: 应为 1 或 3，收到 4`。
3. **YAML 的坑要拦**：重复键、`yes/no/on/off` 被解析成布尔、数字被写成字符串，都在 `yaml_io.py` 里处理。
4. **配置指纹进产物**：`DatasetConfig.fingerprint` 把"决定产物长什么样"的字段算成 12 位指纹，
   写进 `snapshot.yaml`；`train` 读产物时比对，配置改过就拒绝用旧产物（`StaleOutputError`）。

## 代价

- 配置字段多，加一个字段要同步改：dataclass（形状）→ 校验（如需特殊规则）→ 测试。
  一次约 3 个文件，但都在基础层，不影响业务流程。
- 报错信息要人写，写不清楚就等于没校验。我们用 `tests/unit/test_config.py` 的 8 条测试守着
  "写错能不能报、报得准不准"。
- 配置和代码的类型标注是两套东西（YAML 没有类型），靠 `parse` 把 YAML 值转换成标注的类型，
  这条路径本身要测（`test_plan.py`、`test_config.py`）。

## 证据

- `uv run ladybug data list`：只读清单、不读图，1 秒内返回；改错一个字段立即报错并指出位置。
- `tests/unit/test_config.py::test_unknown_key_is_rejected_with_location`（故意少写一个 n）。
- 破坏实验 A（见 `docs/self-assessment.md`）：把 `classes:` 里删掉一个物种 → `prepare` 立刻报
  `class_known` 错误并列出涉及的图片，而不是训练完才发现少了一类。

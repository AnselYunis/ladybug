# ADR-0004：数据集配置先放在一份 `configs/datasets.yaml`

- 状态：已采纳（可推翻，见"什么时候该改"）
- 日期：2026-12-15
- 相关：`configs/datasets.yaml`、`src/ladybug/data/config.py`

## 背景

参考架构里写的是 `configs/datasets/<数据集>/dataset.yaml + exclude.yaml`：一个数据集一个目录，
剔除清单单独一个文件。好处是数据集多了以后互不干扰，坏处是"读配置"要遍历目录、
"数据集清单"要靠列目录得到，而且每个数据集至少两个文件。

## 考虑过的方案

| 方案 | 优点 | 代价 |
| --- | --- | --- |
| A. 一份 `datasets.yaml`，`exclude` 写在数据集段里（选这个） | 一处能看到所有数据集；`data list` 只读一个文件；加载逻辑 30 行 | 文件会随数据集变长；`exclude` 与其它字段混在一起 |
| B. 每数据集一个目录（`<数据集>/dataset.yaml` + `exclude.yaml`） | 隔离好；剔除清单独立、diff 清晰 | 要遍历目录、要定义"哪些目录算数据集"；两个文件要一起改 |
| C. 一份 YAML + 独立的 `exclude/<数据集>.yaml` | 剔除清单独立 | 两个文件、两套加载、两套校验 |

## 决定

用方案 A：`configs/datasets.yaml` 里 `datasets.<名字>` 一段，`exclude` 作为该段的一个映射（`路径: 原因`）。
理由：

1. 本组只有一个数据集（`ladybug`）。为 1 个数据集铺目录结构，是"为未来的可能性付现在的成本"。
2. `exclude` 的每一条必须带原因（`DatasetEntry.__post_init__` 强制），写在同一段里，
   看配置时"为什么剔了这张图"就在旁边，比另开一个文件更不容易脱节。
3. `load_datasets()` 只读一个文件、一次校验完，报错能精确到 `文件 › datasets.ladybug › checks.before_split`。

## 代价

- 数据集增加到 2 个以上时，这个文件会变成 150 行以上，改 A 数据集时容易碰到 B 数据集。
- 剔除清单和数据集配置在同一个 diff 里，审阅时要看清改的是哪一段。
- 扩展项 X4（"每数据集一个目录 + 独立 exclude"）**本组不认领**。

## 什么时候该改

出现第二个数据集，或者 `exclude` 超过 20 条、需要按批次审阅时，按方案 B 迁移：
把 `configs/datasets.yaml` 拆成目录，`load_datasets()` 改成"遍历 `configs/datasets/*/dataset.yaml`"。
因为读取逻辑集中在 `data/config.py` 一个文件里（98 行），这次迁移只影响一个文件和它的测试。

# import 依赖图（程序生成，别手改）

![依赖图](import-graph.png)

- 图：`docs/import-graph.png` ｜ 生成脚本：`docs/import_graph.py`（解析 `src/ladybug/**/*.py` 的 import）
- 读法：**框里 `uses:` 是它直接 import 的包**；箭头只画相邻层的，线越粗 import 越多

## 每个包依赖谁（去重）

| 包 | 文件数 | 行数 | 依赖 |
| --- | ---: | ---: | --- |
| `cli` | 2 | 133 | `data`, `evaluate`, `infer`, `models`, `train` |
| `evaluate` | 7 | 405 | `common`, `data`, `model_io`, `train` |
| `infer` | 7 | 399 | `common`, `data`, `frame_source`, `model_io`, `train` |
| `train` | 10 | 624 | `common`, `data`, `model_io`, `models` |
| `model_io` | 3 | 197 | `common`, `data`, `models` |
| `models` | 10 | 812 | `common`, `data` |
| `data` | 29 | 1582 | `common` |
| `common` | 11 | 1272 | **无** |
| `frame_source` | 15 | 1823 | **无** |

## 包级依赖矩阵（行 import 列，数字 = 次数）

| from \ to | `cli` | `evaluate` | `infer` | `train` | `model_io` | `models` | `data` | `common` | `frame_source` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `cli` |  | **4** | **2** | **2** |  | **2** | **4** |  |  |
| `evaluate` |  |  |  | **14** | **7** |  | **6** | **17** |  |
| `infer` |  |  |  | **8** | **5** |  | **4** | **11** | **8** |
| `train` |  |  |  |  | **6** | **7** | **12** | **20** |  |
| `model_io` |  |  |  |  |  | **4** | **4** | **3** |  |
| `models` |  |  |  |  |  |  | **3** | **24** |  |
| `data` |  |  |  |  |  |  |  | **62** |  |
| `common` |  |  |  |  |  |  |  |  |  |
| `frame_source` |  |  |  |  |  |  |  |  |  |

## 跨包的文件级明细

| 文件 | import 了别的包的什么（次数） |
| --- | --- |
| `cli.py` | data×4, evaluate×4, infer×2, models×2, train×2 |
| `data/artifacts.py` | common×6 |
| `data/checks/registry.py` | common×6 |
| `data/checks/report.py` | common×4 |
| `data/cli.py` | common×7 |
| `data/cli_run.py` | common×6 |
| `data/config.py` | common×14 |
| `data/config_model.py` | common×5 |
| `data/layouts/base.py` | common×2 |
| `data/pipeline.py` | common×5 |
| `data/splitters.py` | common×3 |
| `data/steps.py` | common×4 |
| `evaluate/cli.py` | common×8, data×4, model_io×4, train×5 |
| `evaluate/compare.py` | common×7 |
| `evaluate/run.py` | common×2, data×2, model_io×3, train×9 |
| `infer/cli.py` | common×6, data×2, frame_source×4, model_io×3, train×5 |
| `infer/loop.py` | common×5, frame_source×4 |
| `infer/predictor.py` | model_io×2, train×3 |
| `infer/truth.py` | data×2 |
| `model_io/checkpoint.py` | common×3, data×4, models×2 |
| `model_io/plan.py` | models×2 |
| `models/__main__.py` | common×8, data×3 |
| `models/catalog.py` | common×14 |
| `models/registry.py` | common×2 |
| `train/cli.py` | common×11, data×5, models×4 |
| `train/dataset.py` | common×2, data×7 |
| `train/fit.py` | common×5, model_io×4 |
| `train/loops.py` | common×2 |
| `train/session.py` | model_io×2, models×3 |

## 从图里要看出来的三件事

1. `common` 和 `frame_source` **没有任何项目内依赖**（`uses: —`）：它们在底层，谁都能用它们，它们不知道上面有谁。
2. `evaluate`（14 次）和 `infer`（8 次）**都 import 了 `train`**：刻意的复用，见 `docs/adr/0003`，不是画错了。
3. `cli` 是**唯一** import 了全部阶段包的模块，且都是函数体内 import——启动快，`ladybug --help` 不会拉起 torch。

# 评估报告：smallcnn @ ladybug/test

## 这份数字从哪来

- 模型包：`runs/train/train_20261217-175506_ladybug_smallcnn/best.pt`（第 1 轮，验证准确率 0.2353）
- 数据快照：`a56f94714dab`（准备数据时算的整表指纹，评估前已核对）
- 划分指纹：`2db2826fa920`（test 这一份的内容指纹）
- 参数量：316,970；推理 183.6 张/秒（cpu，含读图和预处理）

## 总指标

| 指标 | 值 |
| --- | --- |
| 准确率 | 0.2213 |
| 宏 F1（主指标） | 0.1589 |

## 每类指标

| 类别 | 精确率 | 召回率 | F1 | 样本数 |
| --- | --- | --- | --- | --- |
| Calvia quatuordecimguttata | 0.2083 | 0.1351 | 0.1639 | 37 |
| Cheilomenes sexmaculata | 0.1304 | 0.0811 | 0.1000 | 37 |
| Coccinella septempunctata | 0.0000 | 0.0000 | 0.0000 | 38 |
| Coccinella transversalis | 1.0000 | 0.0263 | 0.0513 | 38 |
| Exochomus quadripustulatus | 0.1852 | 0.7895 | 0.3000 | 38 |
| Henosepilachna vigintioctopunctata | 0.2500 | 0.6216 | 0.3566 | 37 |
| Hippodamia variegata | 0.3333 | 0.0270 | 0.0500 | 37 |
| Propylea quatuordecimpunctata | 0.2500 | 0.0789 | 0.1200 | 38 |
| Psyllobora vigintimaculata | 0.1333 | 0.0541 | 0.0769 | 37 |
| Tytthaspis sedecimpunctata | 0.3488 | 0.3947 | 0.3704 | 38 |

## 混淆矩阵

行 = 真实类别，列 = 预测类别；对角线上是对的。

| 真实＼预测 | Calvia quatuordeci | Cheilomenes sexmac | Coccinella septemp | Coccinella transve | Exochomus quadripu | Henosepilachna vig | Hippodamia variega | Propylea quatuorde | Psyllobora viginti | Tytthaspis sedecim |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Calvia quatuordeci | 5 | 2 | 0 | 0 | 17 | 9 | 1 | 0 | 0 | 3 |
| Cheilomenes sexmac | 0 | 3 | 0 | 0 | 18 | 13 | 0 | 1 | 1 | 1 |
| Coccinella septemp | 8 | 0 | 0 | 0 | 13 | 11 | 0 | 1 | 4 | 1 |
| Coccinella transve | 0 | 5 | 0 | 1 | 15 | 6 | 0 | 1 | 2 | 8 |
| Exochomus quadripu | 1 | 1 | 0 | 0 | 30 | 0 | 1 | 2 | 0 | 3 |
| Henosepilachna vig | 2 | 4 | 0 | 0 | 3 | 23 | 0 | 2 | 2 | 1 |
| Hippodamia variega | 4 | 2 | 0 | 0 | 12 | 10 | 1 | 1 | 0 | 7 |
| Propylea quatuorde | 1 | 4 | 0 | 0 | 17 | 10 | 0 | 3 | 1 | 2 |
| Psyllobora viginti | 1 | 2 | 0 | 0 | 23 | 7 | 0 | 0 | 2 | 2 |
| Tytthaspis sedecim | 2 | 0 | 0 | 0 | 14 | 3 | 0 | 1 | 3 | 15 |

## 怎么读

- 主指标是宏 F1：10 个类别等权，某一类整体崩掉不会被其他类的高分掩盖。
- 召回率最低的是 Coccinella septempunctata（0.0000），先看混淆矩阵里它被错分成了哪一类。
- 这份报告只在测试集上生成一次：测试集不参与选模型、调超参，否则数字会偏乐观。

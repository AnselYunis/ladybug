# 瓢虫数据集体检报告

- 图片总数：**2500**，可正常打开 2500 张，损坏 0 张
- 物种数：10，图像类型：3
- 总大小：111.1 MB

## 1. 类别 × 类型分布

| 物种 | Closeup | Far | Sketch | 合计 |
|---|---:|---:|---:|---:|
| Calvia quatuordecimguttata | 100 | 100 | 50 | 250 |
| Cheilomenes sexmaculata | 100 | 100 | 50 | 250 |
| Coccinella septempunctata | 100 | 100 | 50 | 250 |
| Coccinella transversalis | 100 | 100 | 50 | 250 |
| Exochomus quadripustulatus | 100 | 100 | 50 | 250 |
| Henosepilachna vigintioctopunctata | 100 | 100 | 50 | 250 |
| Hippodamia variegata | 100 | 100 | 50 | 250 |
| Propylea quatuordecimpunctata | 100 | 100 | 50 | 250 |
| Psyllobora vigintimaculata | 100 | 100 | 50 | 250 |
| Tytthaspis sedecimpunctata | 100 | 100 | 50 | 250 |
| **合计** | 1000 | 1000 | 500 | 2500 |

## 2. 尺寸分布（按类型）

| 类型 | 张数 | 宽 min/中位/max | 高 min/中位/max | 通道模式 |
|---|---:|---|---|---|
| Closeup | 1000 | 48/217/870 | 48/217/869 | RGB:1000 |
| Far | 1000 | 167/766/1024 | 167/766/1024 | RGB:1000 |
| Sketch | 500 | 185/210/220 | 230/260/270 | RGB:500 |

## 3. 过小图片（短边 < 64px）：17 张

- `Dataset/Exochomus quadripustulatus/Exochomus quadripustulatus_Closeup/Exochomus Quadripustulatus_116.jpg` — 48×48
- `Dataset/Cheilomenes sexmaculata/Cheilomenes sexmaculata_Closeup/Cheilomenes Sexmaculata_105.jpg` — 49×49
- `Dataset/Tytthaspis sedecimpunctata/Tytthaspis sedecimpunctata_Closeup/Tytthaspis Sedecimpunctata_128.jpg` — 49×49
- `Dataset/Henosepilachna vigintioctopunctata/Henosepilachna vigintioctopunctata_Closeup/Henosepilachna Vigintioctopunctata_163.jpg` — 50×50
- `Dataset/Henosepilachna vigintioctopunctata/Henosepilachna vigintioctopunctata_Closeup/Henosepilachna Vigintioctopunctata_146.jpg` — 51×51
- `Dataset/Cheilomenes sexmaculata/Cheilomenes sexmaculata_Closeup/Cheilomenes Sexmaculata_124.jpg` — 53×53
- `Dataset/Coccinella transversalis/Coccinella transversalis_Closeup/Coccinella Transversalis_136.jpg` — 54×54
- `Dataset/Coccinella transversalis/Coccinella transversalis_Closeup/Coccinella Transversalis_157.jpg` — 54×55
- `Dataset/Calvia quatuordecimguttata/Calvia quatuordecimguttata_Closeup/Calvia Quatuordecimguttata_130.jpg` — 55×56
- `Dataset/Henosepilachna vigintioctopunctata/Henosepilachna vigintioctopunctata_Closeup/Henosepilachna Vigintioctopunctata_148.jpg` — 56×56
- `Dataset/Cheilomenes sexmaculata/Cheilomenes sexmaculata_Closeup/Cheilomenes Sexmaculata_132.jpg` — 58×58
- `Dataset/Cheilomenes sexmaculata/Cheilomenes sexmaculata_Closeup/Cheilomenes Sexmaculata_121.jpg` — 61×61
- `Dataset/Henosepilachna vigintioctopunctata/Henosepilachna vigintioctopunctata_Closeup/Henosepilachna Vigintioctopunctata_115.jpg` — 62×61
- `Dataset/Tytthaspis sedecimpunctata/Tytthaspis sedecimpunctata_Closeup/Tytthaspis Sedecimpunctata_147.jpg` — 61×61
- `Dataset/Calvia quatuordecimguttata/Calvia quatuordecimguttata_Closeup/Calvia Quatuordecimguttata_159.jpg` — 62×63
- ……共 17 张

## 4. 完全重复的图片（按内容哈希）：3 组

- 2 张相同：`Dataset/Hippodamia variegata/Hippodamia variegata_Far/Hippodamia Variegata_2.jpg`、`Dataset/Hippodamia variegata/Hippodamia variegata_Far/Hippodamia Variegata_24.jpg`
- 2 张相同：`Dataset/Hippodamia variegata/Hippodamia variegata_Far/Hippodamia Variegata_60.jpg`、`Dataset/Hippodamia variegata/Hippodamia variegata_Far/Hippodamia Variegata_72.jpg`
- 2 张相同：`Dataset/Propylea quatuordecimpunctata/Propylea quatuordecimpunctata_Far/Propylea Quatuordecimpunctata_70.jpg`、`Dataset/Propylea quatuordecimpunctata/Propylea quatuordecimpunctata_Far/Propylea Quatuordecimpunctata_96.jpg`

## 5. 损坏 / 无法打开：0 张


## 6. metadata.csv 一致性

- 表内记录：2500 条；目录里找到的图片：2500 张
- 路径在表内但物种名与目录不一致：0 条

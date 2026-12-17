# 文件：src/ladybug/__init__.py
# 作用：瓢虫图像分类（10 类）的工程化实现。分层从下往上：
#
#   common     基础工具：路径、日志、YAML 读写、schema 校验、注册表、运行目录、计时
#   data       数据流水线：组织形式、检查、划分、快照、统计
#   models     模型清单与模型库：注册表、catalog（读 models.yaml）、zoo/（一个家族一个文件）
#   model_io   模型包读写 + 预处理方案：训练写、评估和推理读
#   train      训练：DataLoader、训练循环、产物记录
#   evaluate   评估：指标、报告、多模型对比
#   infer      推理：Predictor、输入源、逐帧循环
#   cli        统一入口：prepare / train / evaluate / predict
#
# 依赖只往下，不往上：上面的层可以 import 下面的层，反过来不行。

__version__ = "0.1.0"

__all__ = ["__version__"]

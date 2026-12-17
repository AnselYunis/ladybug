#!/usr/bin/env python
# @File       : __init__.py.py
# @Path       : ladybug/src/ladybug/infer/__init__.py.py
# @Project    : ladybug
# @Author     : Matri
# @Date       : 2026-12-10 17:03:32
# @Version    : v1.0.0
# @Description:
# @ChangeLog:
#   2026-12-10 17:03:32 | Matri | v1.0.0 | 初始化创建
# -*- coding: utf-8 -*-
# 文件：src/ladybug/infer/__init__.py
# 作用：推理。
#   predictor.py  Predictor：一张 BGR 图 → 预测结果（模型、预处理、类别表全从模型包里读）
#   draw.py       把结果写到图上
#   truth.py      输入的图如果是数据集里登记过的，从快照查出真实类别，顺手核对
#   loop.py       主循环：frame_source 交出一帧，预测一帧
#   cli.py        uv run python predict.py



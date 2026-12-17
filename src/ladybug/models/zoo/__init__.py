#!/usr/bin/env python
# @File       : __init__.py.py
# @Path       : ladybug/src/ladybug/models/zoo/__init__.py.py
# @Project    : ladybug
# @Author     : Matri
# @Date       : 2026-12-09 16:45:13
# @Version    : v1.0.0
# @Description:
# @ChangeLog:
#   2026-12-09 16:45:13 | Matri | v1.0.0 | 初始化创建


# 作用：模型库 —— 这个目录只放模型实现，不放任何框架代码。
#
# 规则（tests/test_model_catalog.py 会检查）：
#   1. 一个家族一个文件，例如 vgg.py；文件里用 @register_model("名字") 登记建模函数；
#      一个家族需要多个文件时（自定义层、权重转换……），升级为子包 vgg/__init__.py，用法不变；
#   2. 下划线开头的是家族共用的辅助代码（如 _torchvision.py），不是模型，扫描时跳过；
#   3. 这里的每个模型文件都要在 configs/models.yaml 登记（可以先写 enabled: false）。
#      新文件写好后运行 uv run python -m ladybug.models scaffold，会打印待粘贴的登记片段；
#   4. 本文件保持为空：不要在这里 import 任何模型。造哪个模型才导入哪个文件，由 catalog.py 负责。
#
# 框架代码（注册表、清单、命令行）在上一层：ladybug/models/registry.py、catalog.py、__main__.py。

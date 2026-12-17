#!/usr/bin/env python
# @File       : naming.py
# @Path       : ladybug/src/ladybug/common/naming.py
# @Project    : ladybug
# @Author     : Matri
# @Date       : 2026-12-07 15:26:53
# @Version    : v1.0.0
# @Description:
# @ChangeLog:
#   2026-12-07 15:26:53 | Matri | v1.0.0 | 初始化创建
# run_id: 启动的时间
# run_stem = train_run_id_数据集名_model

from datetime import datetime


def new_run_id() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def safe_part(text: str) -> str:
    """resnet v2 -> resnet-v2  a/b  -> a-b"""
    # 注意是 c in "_-"（c 是下划线或中划线之一），不是 c == "_-"（c 等于两个字符的字符串，永远不成立）
    return "".join([c if (c.isalnum() or c in "_-") else "-" for c in text])


def run_stem(
    stage: str,
    run_id: str,
    dataset: str | None = None,
    model: str | None = None,
) -> str:
    """拼接出一次运行的主干名称"""
    parts = [stage, run_id]
    if dataset:
        parts.append(dataset)
    if model:
        parts.append(model)
    return "_".join(safe_part(p) for p in parts)


if __name__ == "__main__":
    rid = new_run_id()
    print(run_stem("train", rid, "ladybug", "resnet18"))
    print(run_stem("val", rid, "ladybug", "resnet18"))
    print(run_stem("train", rid, "ladybug", "mobilenet_v3_small"))  # 下划线要原样保留：…_vgg16_bn
    print(run_stem("predict", rid, model="resnet18 v2"))  # 空格换成中划线：…_resnet18-v2

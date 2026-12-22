# 文件：src/ladybug/models/__init__.py
# 作用：模型包的对外接口。用模型的代码只需要：
#
#     from ladybug.models import build_model, get_model_info, list_models
#     info = get_model_info("resnet18")             # in_channels / input_size / norm / lr / batch_size
#     model = build_model("resnet18", num_classes=10, freeze=True)
#
# 目录：
#   models/            框架：registry.py（登记）、catalog.py（读清单、懒加载）、__main__.py（命令行）
#   models/zoo/        模型库：只放模型实现，一个家族一个文件
#
# 加一个新模型：
#   1. 在 zoo/ 新建 xxx.py，写好建模函数并加上 @register_model("xxx")
#   2. 在 configs/models.yaml 里登记（uv run ladybug models scaffold 会打印出待粘贴的片段）
#   3. uv run ladybug models verify xxx    确认清单和代码对得上
# 停用一个模型：models.yaml 里写 enabled: false。不用删代码，也不用改这里。
#
# 和之前的区别：不再在 import ladybug.models 时把所有模型文件都导入一遍（那样的话停用一个模型
# 也得靠删代码 / 改文件名）。现在哪些模型可用由 models.yaml 决定，造哪个模型才导入哪个文件。

from ladybug.models.catalog import (
    ModelCatalog,
    ModelInfo,
    ModelNotAvailable,
    build_model,
    default_catalog,
    get_model_info,
    list_models,
    model_choice,
)
from ladybug.models.registry import register_model

__all__ = [
    "ModelCatalog",
    "ModelInfo",
    "ModelNotAvailable",
    "build_model",
    "default_catalog",
    "get_model_info",
    "list_models",
    "model_choice",
    "register_model",
]

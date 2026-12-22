# 文件：src/ladybug/models/catalog.py
# 作用：模型清单的“配置一侧” —— 读 configs/models.yaml，回答“有哪些模型、哪些启用、各自要什么输入”，
#       并按名字造模型。
#
# 两层分工：
#   registry.py（代码）：@register_model("vgg16") 只登记“怎么造”
#   models.yaml（配置）：登记“用不用、要什么输入、推荐超参”
#
# 目录分工：ladybug/models/ 根目录只放框架（registry、catalog、命令行）；模型实现都在 ladybug/models/zoo/。
#   models.yaml 里 module 只写文件名时（如 vgg）就在 zoo 里找，所以短名只能指向模型，不会误指向框架文件。
#
# 懒加载：造某个模型时才 import 它所在的 .py 文件。
#   停用的家族根本不会被 import —— 某个模型文件暂时写坏了、或者依赖的库没装，停用它，
#   其他模型照常工作。这才是真正的“拔掉”；如果 import 时仍把所有文件都导入一遍，停用只是“看不见”。
#
# 读清单时就做完全部静态校验（拼错的键、类型、取值范围、重名），写错了程序一启动就报，
# 而不是训练到一半才发现。“清单和代码是否对得上”需要真的 import，见 load_builder 和 verify 命令。

import difflib
import importlib
import inspect
import pkgutil
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from typing import Any, Literal

from ladybug.common.paths import CONFIG_DIR, rel
from ladybug.common.registry import NAME_RULE
from ladybug.common.schema import ConfigError, bind_params, check_keys, join, parse, without_extensions
from ladybug.common.yaml_io import load_yaml
from ladybug.models.registry import BUILDERS, declared_in

__all__ = [
    "ModelCatalog",
    "ModelInfo",
    "ModelNotAvailable",
    "default_catalog",
    "list_models",
    "get_model_info",
    "build_model",
    "zoo_modules",
    "import_all_model_files",
    "ZOO_PACKAGE",
]

ZOO_PACKAGE = "ladybug.models.zoo"  # 模型库：这里只有模型实现（见 zoo/__init__.py 的规则）
DEFAULT_PATH = CONFIG_DIR / "models.yaml"
SUPPORTED_VERSION = 1


class ModelNotAvailable(LookupError):
    """这个模型现在用不了：清单里没有 / 已停用 / 清单和代码对不上。消息里会说明是哪一种、怎么改。"""


# ---------------------------------------------------------------- 清单的格式


@dataclass(frozen=True)
class ModelSpec:
    """清单里一个模型的字段（家族的 defaults 与模型自己写的字段合并之后）。"""

    in_channels: Literal[1, 3]
    input_size: int
    norm: Literal["dataset", "imagenet"]
    lr: float
    batch_size: int
    enabled: bool = True
    description: str = ""

    def __post_init__(self) -> None:
        if self.norm == "imagenet" and self.in_channels != 3:
            raise ValueError("norm: imagenet 要求 in_channels: 3（ImageNet 的均值方差是三通道的）")
        if not 32 <= self.input_size <= 1024:
            raise ValueError(f"input_size 应在 32～1024 之间，收到 {self.input_size}")
        if self.lr <= 0:
            raise ValueError(f"lr 必须 > 0，收到 {self.lr}")
        if self.batch_size < 1:
            raise ValueError(f"batch_size 必须 ≥ 1，收到 {self.batch_size}")


_SPEC_FIELDS = tuple(ModelSpec.__dataclass_fields__)


@dataclass(frozen=True)
class FamilySpec:
    """清单里一个家族。models 先原样收下，和 defaults 合并后再逐个按 ModelSpec 校验。"""

    module: str
    models: dict[str, dict[str, Any] | None]
    defaults: dict[str, Any] = field(default_factory=dict)
    enabled: bool = True


# ---------------------------------------------------------------- 对外的模型信息


@dataclass(frozen=True)
class ModelInfo:
    """一个模型的完整信息。数据、训练、推理代码都查它，自己不做“如果是 VGG 就……”的判断。"""

    name: str
    family: str
    module: str  # 完整模块路径，如 ladybug.models.zoo.vgg
    enabled: bool  # 模型自己和所在家族都启用才算启用
    description: str
    in_channels: int
    input_size: int
    norm: str
    lr: float
    batch_size: int

    @property
    def builder(self) -> Callable[..., Any]:
        """建模函数。第一次访问时才 import 所在模块。"""
        return load_builder(self)

    @property
    def options(self) -> dict[str, Any]:
        """建模函数除 num_classes 外的参数及默认值，例如 {"pretrained": True, "freeze": False}。"""
        params = list(inspect.signature(self.builder).parameters.values())[1:]
        return {p.name: p.default for p in params}


def load_builder(info: ModelInfo) -> Callable[..., Any]:
    """import 模型所在的模块、取出建模函数，并核对它确实登记在清单写的那个模块里。"""
    try:
        importlib.import_module(info.module)
    except Exception as e:
        raise ModelNotAvailable(
            f"模型 {info.name}：导入 {info.module} 失败（{type(e).__name__}: {e}）。"
            f"暂时不用这个家族的话，在 models.yaml 里给 families.{info.family} 加上 enabled: false"
        ) from e
    actual = declared_in(info.name)
    if actual is None:
        raise ModelNotAvailable(
            f"模型 {info.name}：models.yaml 说它在 {info.module}，但这个文件里没有 @register_model({info.name!r})"
        )
    if actual != info.module:
        raise ModelNotAvailable(f"模型 {info.name}：models.yaml 写的 module 是 {info.module}，但它实际登记在 {actual}")
    return BUILDERS.get(info.name)


# ---------------------------------------------------------------- 清单


class ModelCatalog:
    """一份模型清单。平时用 default_catalog()（即 configs/models.yaml）；测试或实验时可以另外加载一份。"""

    def __init__(
        self, models: dict[str, ModelInfo], source: Path, disabled_reasons: dict[str, str] | None = None
    ) -> None:
        self._models = models
        self._disabled_reasons = disabled_reasons or {}
        self.source = Path(source)

    @classmethod
    def from_yaml(cls, path: str | Path = DEFAULT_PATH) -> "ModelCatalog":
        path = Path(path)
        where = rel(path)
        raw = without_extensions(load_yaml(path))
        check_keys(raw, ("version", "families"), where)
        if raw.get("version") != SUPPORTED_VERSION:
            raise ConfigError(f"{where}: version 应为 {SUPPORTED_VERSION}，收到 {raw.get('version')!r}")
        families = raw.get("families") or {}
        if not isinstance(families, dict):
            raise ConfigError(f"{where} › families: 应为“家族名: …”映射")

        models: dict[str, ModelInfo] = {}
        reasons: dict[str, str] = {}
        for family_name, family_raw in families.items():
            family_where = f"{where} › families.{family_name}"
            family = parse(FamilySpec, family_raw, family_where)
            check_keys(family.defaults, _SPEC_FIELDS, join(family_where, "defaults"))
            module = family.module if "." in family.module else f"{ZOO_PACKAGE}.{family.module}"

            for name, model_raw in family.models.items():
                model_where = join(family_where, f"models.{name}")
                if not NAME_RULE.fullmatch(str(name)):
                    raise ConfigError(f"{model_where}: 模型名不合法（要求小写字母开头，只含小写字母、数字、下划线）")
                if name in models:
                    raise ConfigError(f"{model_where}: 模型名重复，families.{models[name].family} 里已经有一个 {name}")
                spec = parse(ModelSpec, {**family.defaults, **(model_raw or {})}, model_where)
                models[name] = ModelInfo(
                    name=name,
                    family=family_name,
                    module=module,
                    enabled=family.enabled and spec.enabled,
                    description=spec.description,
                    in_channels=spec.in_channels,
                    input_size=spec.input_size,
                    norm=spec.norm,
                    lr=spec.lr,
                    batch_size=spec.batch_size,
                )
                if not family.enabled:
                    reasons[name] = f"家族 {family_name} 设为 enabled: false"
                elif not spec.enabled:
                    reasons[name] = "模型自身设为 enabled: false"
        return cls(models, path, reasons)

    # ---- 查询 ----

    def names(self, *, include_disabled: bool = False) -> list[str]:
        return sorted(n for n, m in self._models.items() if include_disabled or m.enabled)

    def infos(self, *, include_disabled: bool = False) -> list[ModelInfo]:
        return [self._models[n] for n in self.names(include_disabled=include_disabled)]

    def disabled_reason(self, name: str) -> str | None:
        return self._disabled_reasons.get(name)

    def get(self, name: str, *, allow_disabled: bool = False) -> ModelInfo:
        info = self._models.get(name)
        if info is None:
            guess = difflib.get_close_matches(name, list(self._models), n=1)
            hint = f"是不是想写 {guess[0]!r}？" if guess else ""
            raise ModelNotAvailable(
                f"{rel(self.source)} 里没有模型 {name!r}。{hint}已启用的：{', '.join(self.names())}"
            )
        if not info.enabled and not allow_disabled:
            raise ModelNotAvailable(
                f"模型 {name!r} 已停用（{self._disabled_reasons[name]}，见 {rel(self.source)}），"
                f"要用它就把对应的 enabled 改成 true"
            )
        return info

    def unlisted(self) -> list[str]:
        """代码里登记了、清单里没有的模型（只统计已经 import 过的模块，先调用 import_all_model_files）。"""
        return sorted(set(BUILDERS.names()) - set(self._models))

    # ---- 造模型 ----

    def build(self, name: str, num_classes: int, *, for_inference: bool = False, **options: Any):
        """按名字造模型：查清单（是否存在、是否启用）→ 懒加载建模函数 → 校验参数 → 调用。

        options：建模函数的可选参数，例如 pretrained=False、freeze=True。参数名或类型不对当场报错。
        for_inference=True：马上要从 best.pt 加载权重，只需要网络结构：自动传 pretrained=False、freeze=False
        （不下载预训练权重；冻结只影响训练，推理时传进去只会触发“冻结了随机初始化的主干”这类误导性的警告）。
        """
        info = self.get(name)
        builder = load_builder(info)
        kwargs = bind_params(builder, options, where=f"build_model({name!r})", skip=1)
        if for_inference:
            for key in ("pretrained", "freeze"):
                if key in info.options:
                    kwargs[key] = False
        return builder(num_classes=num_classes, **kwargs)


@cache
def default_catalog() -> ModelCatalog:
    """configs/models.yaml 对应的清单。第一次用到时读取，同一进程里之后都复用。"""
    return ModelCatalog.from_yaml(DEFAULT_PATH)


def list_models(*, include_disabled: bool = False) -> list[str]:
    """已启用的模型名（排好序）。include_disabled=True 时包括停用的。"""
    return default_catalog().names(include_disabled=include_disabled)


def get_model_info(name: str) -> ModelInfo:
    return default_catalog().get(name)


def model_choice(value: str) -> str:
    """命令行 --model 的校验函数。名字写错或模型已停用时，说清原因，而不是只说 "invalid choice"。

    停用不是笔误，所以两种情况分开报：
      名字不存在 → 带上"是不是想写 xxx"的猜测 + 已启用清单；
      名字存在但停用 → 说清是谁设的 enabled: false，怎么打开。
    argparse 会捕获 ValueError 并打印成 "argument --model: <原因>"，退出码 2。
    """
    catalog = default_catalog()
    try:
        info = catalog.get(value, allow_disabled=True)
    except ModelNotAvailable as exc:
        raise ValueError(str(exc)) from None
    if not info.enabled:
        raise ValueError(
            f"模型 {value!r} 已停用（{catalog.disabled_reason(value)}），"
            f"要用它就把对应的 enabled 改成 true；已启用的：{', '.join(catalog.names())}"
        )
    return value


def build_model(name: str, num_classes: int, *, for_inference: bool = False, **options: Any):
    return default_catalog().build(name, num_classes, for_inference=for_inference, **options)


def zoo_modules() -> list[str]:
    """模型库里所有模型文件（或子包）的完整模块名。只列文件名，不 import，不需要 torch。

    规则很简单：zoo/ 里不以下划线开头的就是模型。以前模型和框架文件混在一个目录，
    只能靠一份“哪些不是模型”的黑名单来区分，每加一个框架文件都得记得更新它。
    """
    package = importlib.import_module(ZOO_PACKAGE)
    return sorted(
        f"{ZOO_PACKAGE}.{m.name}" for m in pkgutil.iter_modules(package.__path__) if not m.name.startswith("_")
    )


def import_all_model_files() -> dict[str, str]:
    """把模型库里所有模型文件都 import 一遍（verify / scaffold 用），返回 {模块: 导入失败原因}。

    平时不需要调用它：造模型时只 import 用得到的那个文件。
    """
    failures: dict[str, str] = {}
    for full in zoo_modules():
        try:
            importlib.import_module(full)
        except Exception as e:
            failures[full] = f"{type(e).__name__}: {e}"
    return failures

# 文件：src/ladybug/common/registry.py
# 作用：通用注册表 ——“名字 → 实现”的花名册。
#       模型建模函数、数据扫描方式、数据检查项、划分方法共用这一份实现，
#       所以四处的命名规则、重名检测、报错格式完全一样，改一处就改了全部。
#
#   LAYOUTS = Registry("扫描方式")
#
#   @LAYOUTS.register("class_folders")
#   def class_folders(root): ...
#
#   LAYOUTS.get("class_folder")     # 查不到：列出全部可选名字，并提示“是不是想写 class_folders”
#   LAYOUTS.names()                 # 排好序的全部名字
#
# 分工：注册表只回答“代码里有什么”；“用哪些、怎么配”由 configs/*.yaml 决定。
# 想停用某个东西，改配置即可，不用删代码。

import difflib
import re
from collections.abc import Callable, Iterator
from typing import Generic, TypeVar

__all__ = ["Registry", "RegistryLookupError", "NAME_RULE"]

T = TypeVar("T")

# 合法的名字：小写字母开头，只含小写字母、数字、下划线（要出现在命令行、文件名、配置、日志里）
NAME_RULE = re.compile(r"[a-z][a-z0-9_]*")


class RegistryLookupError(KeyError):
    """按名字查不到。（KeyError 默认会给消息加引号、把换行转义，这里改成原样输出）"""

    def __str__(self) -> str:
        return str(self.args[0])


def _origin_of(item: object) -> str:
    return f"{getattr(item, '__module__', '?')}:{getattr(item, '__qualname__', repr(item))}"


class Registry(Generic[T]):
    def __init__(self, kind: str) -> None:
        self.kind = kind  # 写进报错信息里，例如“模型”“数据检查项”
        self._items: dict[str, T] = {}
        self._origins: dict[str, str] = {}  # 名字 → 在哪儿定义的（重名时告诉你两处位置）

    def add(self, name: str, item: T, *, origin: str | None = None) -> T:
        """登记一项。同一个名字被两处不同的代码使用时报错（同一处代码重复执行则无妨）。"""
        if not NAME_RULE.fullmatch(name):
            raise ValueError(f"{self.kind}名不合法: {name!r}（要求小写字母开头，只含小写字母、数字、下划线）")
        origin = origin or _origin_of(item)
        old = self._origins.get(name)
        if old is not None and old != origin:
            raise ValueError(f"{self.kind}名 {name!r} 重复注册：{old} 和 {origin} 都用了这个名字")
        self._items[name] = item
        self._origins[name] = origin
        return item

    def register(self, name: str) -> Callable[[T], T]:
        """装饰器写法：@REG.register("名字")。被装饰的对象原样返回。"""

        def decorator(item: T) -> T:
            return self.add(name, item)

        return decorator

    def get(self, name: str) -> T:
        if name not in self._items:
            raise RegistryLookupError(self.missing_message(name))
        return self._items[name]

    def missing_message(self, name: str) -> str:
        guess = difflib.get_close_matches(name, self.names(), n=1)
        hint = f"是不是想写 {guess[0]!r}？" if guess else ""
        return f"没有名为 {name!r} 的{self.kind}。{hint}可选：{', '.join(self.names()) or '（空）'}"

    def origin(self, name: str) -> str:
        return self._origins[name]

    def names(self) -> list[str]:
        return sorted(self._items)

    def __contains__(self, name: object) -> bool:
        return name in self._items

    def __iter__(self) -> Iterator[str]:
        return iter(self.names())

    def __len__(self) -> int:
        return len(self._items)

    def __repr__(self) -> str:
        return f"Registry({self.kind!r}, {len(self)} 项)"

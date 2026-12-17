# 文件：src/ladybug/common/yaml_io.py
# 作用：项目里所有 YAML 的读和写都走这里。
#
#   load_yaml(path)                     读文件，返回 dict
#   loads_yaml(text, source=...)        读字符串（测试、命令行片段用）
#   dump_yaml(path, data, header=...)   写文件：原子写入、中文原样、键保持原顺序
#   dumps_yaml(data)                    写成字符串
#
# 为什么不直接用 yaml.safe_load / yaml.safe_dump？PyYAML 按 YAML 1.1 解析，有几个坑，
# 每一个都会让配置“看起来对、实际错”，而且不报错：
#   1. 重复的键悄悄覆盖：复制粘贴出两个 vgg16:，后一个生效        → 这里直接报错，带两处的行号
#   2. 1e-3 被当成字符串（1.1 要求科学计数法里必须有小数点）       → 这里按 YAML 1.2 认成小数
#   3. yes / no / on / off 被当成布尔值（类别名叫 no 就出事了）    → 这里只认 true / false
#   4. 报错信息里没有文件名                                       → 这里统一是“文件:行:列: 原因”
# 写的一侧：
#   5. 写到一半崩溃会留下半个文件 → 先写临时文件再 os.replace：要么是新的完整文件，要么原文件不动
#   6. 同一个对象出现两次会写成 &id001 / *id001 锚点，人看不懂 → 关掉
#   7. 读写规则要对称：写出去的字符串 "1e-3" 必须加引号，否则按上面第 2 条读回来就成了小数
#
# 注意：dump_yaml 会整份重写文件，原文件里的注释不会保留。
# 所以它用来写程序产物（快照信息、检查报告），不用来改人手写的配置（configs/*.yaml）。

import os
import re
from collections.abc import Mapping, Set
from pathlib import Path, PurePath
from typing import Any

import yaml

__all__ = ["YamlError", "load_yaml", "loads_yaml", "dump_yaml", "dumps_yaml"]

_BOOL_TAG = "tag:yaml.org,2002:bool"
_FLOAT_TAG = "tag:yaml.org,2002:float"
_MERGE_TAG = "tag:yaml.org,2002:merge"

# YAML 1.2 的布尔：只有 true / false 这一组
_BOOL_12 = re.compile(r"^(?:true|True|TRUE|false|False|FALSE)$")
# YAML 1.2 的小数：1.5  .5  1.  1.5e-3  1e-3  -2E10  .inf  .nan
_FLOAT_12 = re.compile(
    r"""^(?:
      [-+]?(?:[0-9][0-9_]*\.[0-9_]*|\.[0-9][0-9_]*)(?:[eE][-+]?[0-9]+)?
    | [-+]?[0-9][0-9_]*[eE][-+]?[0-9]+
    | [-+]?\.(?:inf|Inf|INF)
    | \.(?:nan|NaN|NAN)
)$""",
    re.X,
)


class YamlError(ValueError):
    """YAML 读不了 / 写不了。消息里带着文件名和行列号。"""


# ---------------------------------------------------------------- 读


class _StrictLoader(yaml.SafeLoader):
    """SafeLoader + 重复键报错 + YAML 1.2 的布尔与小数规则。"""

    def construct_mapping(self, node, deep=False):
        seen: dict[Any, yaml.Mark] = {}
        for key_node, _ in node.value:
            if key_node.tag == _MERGE_TAG:  # “<<: *锚点”合并进来的键允许被覆盖，不算重复
                continue
            key = self.construct_object(key_node, deep=True)
            try:
                first = seen.get(key)
            except TypeError:  # 不可哈希的键交给父类去报错
                continue
            if first is not None:
                raise yaml.constructor.ConstructorError(
                    None, None, f"键 {key!r} 重复出现（第 {first.line + 1} 行已经写过一次）", key_node.start_mark
                )
            seen[key] = key_node.start_mark
        return super().construct_mapping(node, deep=deep)


# 去掉 1.1 的布尔 / 小数规则，换成 1.2 的
_StrictLoader.yaml_implicit_resolvers = {
    first: [(tag, rx) for tag, rx in resolvers if tag not in (_BOOL_TAG, _FLOAT_TAG)]
    for first, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
_StrictLoader.add_implicit_resolver(_BOOL_TAG, _BOOL_12, list("tTfF"))
_StrictLoader.add_implicit_resolver(_FLOAT_TAG, _FLOAT_12, list("-+0123456789."))


def _error_text(source: str, e: yaml.YAMLError) -> str:
    if isinstance(e, yaml.MarkedYAMLError):
        mark = e.problem_mark or e.context_mark
        where = f"{source}:{mark.line + 1}:{mark.column + 1}" if mark else source
        reason = "；".join(part for part in (e.context, e.problem) if part)
        return f"{where}: {reason}"
    return f"{source}: {e}"


def loads_yaml(text: str, source: str = "<字符串>") -> dict[str, Any]:
    """解析 YAML 文本。顶层必须是映射（键: 值）；空内容返回 {}。"""
    try:
        data = yaml.load(text, Loader=_StrictLoader)
    except yaml.YAMLError as e:
        raise YamlError(_error_text(source, e)) from None
    if data is None:  # 空文件，或者全是注释
        return {}
    if not isinstance(data, dict):
        raise YamlError(f"{source}: 顶层必须是“键: 值”映射，实际是 {type(data).__name__}")
    return data


def load_yaml(path: str | Path) -> dict[str, Any]:
    """读 YAML 文件。utf-8-sig：Windows 记事本存的带 BOM 的 UTF-8 也能读。"""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"找不到 YAML 文件：{path}")
    return loads_yaml(path.read_text(encoding="utf-8-sig"), source=str(path))


# ---------------------------------------------------------------- 写


class _CleanDumper(yaml.SafeDumper):
    """不写锚点；Path / tuple / set / numpy 数字都转成普通 YAML。"""

    def ignore_aliases(self, data):
        return True


# 1.1 的规则保留（"yes" 照样加引号，别的工具读也不会错），再加上 1.2 的小数规则（"1e-3" 要加引号）
_CleanDumper.add_implicit_resolver(_FLOAT_TAG, _FLOAT_12, list("-+0123456789."))


def _represent_other(dumper: yaml.SafeDumper, data: Any):
    if isinstance(data, PurePath):
        return dumper.represent_str(data.as_posix())  # 统一写正斜杠，Windows / Linux 读出来一样
    if isinstance(data, Mapping):
        return dumper.represent_dict(dict(data))
    if isinstance(data, (tuple, Set)):
        items = sorted(data) if isinstance(data, Set) else list(data)
        return dumper.represent_list(items)
    item = getattr(data, "item", None)  # numpy 标量（np.float64 等）有 .item()
    if callable(item):
        return dumper.represent_data(item())
    raise yaml.representer.RepresenterError(f"不知道怎么把 {type(data).__name__} 写成 YAML：{data!r}")


_CleanDumper.add_representer(tuple, _represent_other)
_CleanDumper.add_representer(set, _represent_other)
_CleanDumper.add_multi_representer(object, _represent_other)


def dumps_yaml(data: Any) -> str:
    """把数据写成 YAML 文本：中文不转义、键保持插入顺序、块状缩进。"""
    try:
        return yaml.dump(
            data,
            Dumper=_CleanDumper,
            allow_unicode=True,
            sort_keys=False,
            default_flow_style=False,
            indent=2,
            width=120,
        )
    except yaml.YAMLError as e:
        raise YamlError(f"写 YAML 失败：{e}") from None


def dump_yaml(path: str | Path, data: Any, *, header: str | None = None) -> Path:
    """写 YAML 文件（原子写入）。header：写在文件开头的说明，每行自动加 “# ”。"""
    path = Path(path)
    text = dumps_yaml(data)
    if header:
        comment = "\n".join(f"# {line}".rstrip() for line in header.strip().splitlines())
        text = f"{comment}\n\n{text}"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)  # 同一目录内的 replace 是原子的
    finally:
        tmp.unlink(missing_ok=True)
    return path


if __name__ == "__main__":
    sample = """
    lr: 1e-3          # 标准 PyYAML 会把它读成字符串
    answer: no        # 标准 PyYAML 会把它读成 False
    path_like: 1.2.3
    """
    print(loads_yaml(sample.replace("\n    ", "\n")))
    print(dumps_yaml({"名字": "演示", "s": "1e-3", "p": Path("a") / "b", "t": (1, 2)}))
    try:
        loads_yaml("a: 1\nb: 2\na: 3\n", source="demo.yaml")
    except YamlError as err:
        print("重复键 →", err)

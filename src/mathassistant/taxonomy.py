"""Single source of truth for class names.

The order is part of the checkpoint contract. If you change it, retrain all
models; never reorder only the frontend dropdown.
"""

from __future__ import annotations

import csv
from pathlib import Path
from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class Symbol:
    key: str
    glyph: str
    zh: str
    en: str
    group: str


def _d(n: int) -> Symbol:
    return Symbol(str(n), str(n), f"数字 {n}", str(n), "digit")


# 用户清单中的完整 25 类，顺序固定。
FULL25: tuple[Symbol, ...] = (
    *(_d(i) for i in range(10)),
    Symbol("plus", "+", "加号", "plus", "basic"),
    Symbol("minus", "−", "减号", "minus", "basic"),
    Symbol("times", "×", "乘号", "times", "basic"),
    Symbol("div", "÷", "除号", "div", "basic"),
    Symbol("equal", "=", "等号", "equal", "basic"),
    Symbol("pi", "π", "圆周率 π", "pi", "basic"),
    Symbol("integral", "∫", "积分号", "integral", "advanced"),
    Symbol("sum", "∑", "求和号", "sum", "advanced"),
    Symbol("partial", "∂", "偏导号", "partial", "advanced"),
    Symbol("infinity", "∞", "无穷", "infinity", "advanced"),
    Symbol("sqrt", "√", "根号", "sqrt", "advanced"),
    Symbol("alpha", "α", "阿尔法 α", "alpha", "greek"),
    Symbol("beta", "β", "贝塔 β", "beta", "greek"),
    Symbol("theta", "θ", "西塔 θ", "theta", "greek"),
    Symbol("lambda", "λ", "拉姆达 λ", "lambda", "greek"),
)

CORE16: tuple[Symbol, ...] = tuple(s for s in FULL25 if s.group in {"digit", "basic"})
ADVANCED9: tuple[Symbol, ...] = tuple(s for s in FULL25 if s.group not in {"digit", "basic"})
# 公开数据实测版：0–9 与 + − × ÷ = 五则运算符，共 15 类。
# 这些类别全部来自同一个公开手写数据集，可直接训练、演示；它不包含 π。
PUBLIC15: tuple[Symbol, ...] = tuple(s for s in FULL25 if s.group == "digit" or s.key in {"plus", "minus", "times", "div", "equal"})

# 桌面 hand_written_data 实际包含的 23 类，顺序与 prepare_hand23.py 按目录名排序
# 生成的标签编号 0..22 一一对应。多出来的小数点、x/y/z 也在这里登记，供训练和界面显示。
_DECIMAL = Symbol("decimal_point", ".", "小数点", "decimal point", "extra")
_X = Symbol("x", "x", "字母 x", "variable x", "extra")
_Y = Symbol("y", "y", "字母 y", "variable y", "extra")
_Z = Symbol("z", "z", "字母 z", "variable z", "extra")
_FULL = {s.key: s for s in FULL25}
HAND23: tuple[Symbol, ...] = (
    *(s for s in FULL25 if s.group == "digit"),
    _FULL["plus"], _DECIMAL, _FULL["div"], _FULL["equal"], _FULL["integral"],
    _FULL["times"], _FULL["pi"], _FULL["sqrt"], _FULL["minus"], _FULL["sum"],
    _X, _Y, _Z,
)

# Append-only: preserve every hand23 checkpoint index.
with Path(__file__).with_name("math90.csv").open(encoding="utf-8-sig", newline="") as f:
    MATH90_ROWS = tuple(csv.DictReader(f))
MATH90 = HAND23 + tuple(
    Symbol(row["key"], row["glyph"], row["zh"], row["en"], row["group"])
    for row in MATH90_ROWS
)
if len(MATH90) != 90 or len({s.key for s in MATH90}) != 90:
    raise ValueError("math90.csv must supply 67 distinct additional symbols")

# Keep all 90 existing indices. x, y and z are already in HAND23.
LATIN = "abcdefghijklmnopqrstuvwABCDEFGHIJKLMNOPQRSTUVWXYZ"
with Path(__file__).with_name("math165.csv").open(encoding="utf-8-sig", newline="") as f:
    MATH165_ROWS = tuple(csv.DictReader(f))
MATH165 = MATH90 + tuple(
    Symbol(letter, letter, "自然常数 e" if letter=="e" else "字母 "+letter, letter, "latin")
    for letter in LATIN
) + tuple(
    Symbol(r["key"],r["glyph"],r["zh"],r["en"],r["group"]) for r in MATH165_ROWS
)
if len(MATH165)!=165 or len({s.key for s in MATH165})!=165:
    raise ValueError("Invalid math165 labels")

# Five additional classes from HASYv2. Preserve the math165 label order.
EXTRA5 = (
    Symbol("nexists", "∄", "不存在", "does not exist", "logic"),
    Symbol("mp", "∓", "负正号", "minus or plus", "operation"),
    Symbol("cong", "≅", "全等或同构", "congruent or isomorphic", "relation"),
    Symbol("ni", "∋", "包含元素", "contains as element", "sets"),
    Symbol("nsubseteq", "⊈", "不是子集", "not a subset of", "sets"),
)
MATH170 = MATH165 + EXTRA5

PROFILES: dict[str, tuple[Symbol, ...]] = {"public15": PUBLIC15, "core16": CORE16, "full25": FULL25, "hand23": HAND23, "math90": MATH90, "math165": MATH165, "math170": MATH170}
# 课程最终目标先用 core16；随项目附带的只读演示权重用 public15。
DEFAULT_PROFILE = "core16"


def default_ui_profile(root: Path) -> str:
    for name in ("math170","math165","math90"):
        if all((root / ("models_"+name) / f"{model}.pt").is_file()
               for model in ("mlp", "cnn", "cnn_aug")):
            return name
    return "public15"


def model_directory(root: Path, profile: str) -> Path:
    return root / ("models_"+profile if profile in ("math90","math165","math170") else "models")


def get_classes(profile: str = DEFAULT_PROFILE) -> tuple[Symbol, ...]:
    try:
        return PROFILES[profile]
    except KeyError as exc:
        raise ValueError(f"未知类别配置 {profile!r}，可选：{', '.join(PROFILES)}") from exc


def keys_for(profile: str = DEFAULT_PROFILE) -> list[str]:
    return [s.key for s in get_classes(profile)]


def symbols_from_keys(keys: Iterable[str]) -> tuple[Symbol, ...]:
    by_key = {s.key: s for s in (*MATH170, *FULL25)}
    unknown = [k for k in keys if k not in by_key]
    if unknown:
        raise ValueError(f"清单含未知类别：{unknown}")
    return tuple(by_key[k] for k in keys)


def class_table(profile: str = DEFAULT_PROFILE) -> str:
    lines = ["key\tglyph\t中文名\tEnglish\t组别"]
    for s in get_classes(profile):
        lines.append(f"{s.key}\t{s.glyph}\t{s.zh}\t{s.en}\t{s.group}")
    return "\n".join(lines)


if __name__ == "__main__":
    print("CORE16 =", keys_for("core16"))
    print("FULL25 =", keys_for("full25"))

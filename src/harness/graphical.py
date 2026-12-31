"""图形化编程后端：积木定义表 / 工作区校验 / 序列化 / Python 生成 / 项目存取。

分层与 Mind+ 一致，但不复制其闭源美术与专有积木源码：
    工具箱分类（CATEGORIES） → 积木定义（BLOCK_TYPES / 前端 blocks.js）
    → 工作区 JSON 序列化（Blockly.serialization.workspaces）
    → Python 代码生成（本模块 generate_python，前端 Blockly.Python 同步预览）
    → 运行时（graphical_runtime.py） → 预览（前端 canvas）。

安全边界（与工作台其余 API 同一套口径）：
- 工作区 JSON 是**数据**，块类型 / 输入名 / 字段名 / 深度 / 数量全部白名单；
- 生成代码只调用本文件内嵌的 _ForgehandStage，不产生 import 任意模块、
  不产生 eval / exec / 文件读写 / 网络调用，变量名与字符串都经过转义；
- 项目文件固定在 <项目>/graphical/ 下，文件名白名单，越界直接拒绝；
- 运行交给 graphical_runtime（复用 core.sandbox 的环境清洗与 rlimit）。
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

GRAPHICAL_DIR = "graphical"
MAX_BLOCKS = 400
MAX_DEPTH = 20
MAX_PROJECT_BYTES = 512 * 1024
MAX_NUMBER = 1_000_000.0
MAX_STRING = 200
MAX_REPEAT = 200
MAX_WAIT = 2.0
NAME_RE = re.compile(r"^[A-Za-z0-9_\-\u4e00-\u9fff]{1,48}$")
# 变量名只作运行时 dict 的 key（前置 json 转义），不是 Python 标识符，
# 允许中文是为了初学者；但绝不放进 exec / 属性名 / f-string 表达式。
VAR_RE = re.compile(r"^[A-Za-z_\u4e00-\u9fff][A-Za-z0-9_\u4e00-\u9fff]{0,31}$")
COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
ARITH_OPS = {"+", "-", "*", "/", "%"}
COMPARE_OPS = {">", "<", "==", ">=", "<=", "!="}

# Python 基础函数白名单：(最少参数, 最多参数)。只开放表达式/纯计算类；
# open / input / eval / exec / compile / globals 等留给后续“插件”层，不直接暴露。
PY_FUNCTIONS: dict[str, tuple[int, int]] = {
    "range": (1, 2), "len": (1, 1), "abs": (1, 1), "sum": (1, 2),
    "min": (1, 2), "max": (1, 2), "round": (1, 2), "pow": (2, 2),
    "divmod": (2, 2), "str": (1, 1), "int": (1, 2), "float": (1, 1),
    "bool": (1, 1), "list": (0, 1), "tuple": (0, 1), "set": (0, 1),
    "dict": (0, 1), "frozenset": (0, 1), "complex": (1, 2),
    "type": (1, 1), "repr": (1, 1), "ascii": (1, 1), "format": (1, 2),
    "chr": (1, 1), "ord": (1, 1), "hex": (1, 1), "bin": (1, 1),
    "oct": (1, 1), "any": (1, 1), "all": (1, 1), "sorted": (1, 1),
    "reversed": (1, 1), "enumerate": (1, 2), "zip": (2, 2),
    "isinstance": (2, 2), "iter": (1, 1), "next": (1, 2),
    "hash": (1, 1), "id": (1, 1),
}

# 工具箱分类（前端 toolbox XML 与后端白名单共用同一顺序）。
CATEGORIES: list[dict[str, Any]] = [
    {"id": "event", "name": "事件", "colour": "#e05a47",
     "blocks": ["fh_event_start"]},
    {"id": "motion", "name": "运动", "colour": "#3c7dd9",
     "blocks": ["fh_move", "fh_turn"]},
    {"id": "looks", "name": "外观", "colour": "#8b5cf6",
     "blocks": ["fh_say", "fh_show", "fh_hide", "fh_color"]},
    {"id": "control", "name": "控制", "colour": "#e09a2f",
     "blocks": ["fh_repeat", "fh_if", "fh_if_else", "fh_wait"]},
    {"id": "sensing", "name": "侦测", "colour": "#38a3a5",
     "blocks": ["fh_sense_x", "fh_sense_y", "fh_sense_heading"]},
    {"id": "operator", "name": "运算", "colour": "#4caf50",
     "blocks": ["fh_number", "fh_text", "fh_arith", "fh_compare"]},
    {"id": "pen", "name": "画笔", "colour": "#0ea5e9",
     "blocks": ["fh_pen_down", "fh_pen_up", "fh_clear"]},
    {"id": "sound", "name": "声音", "colour": "#ec4899",
     "blocks": ["fh_beep"]},
    {"id": "python", "name": "Python 函数", "colour": "#64748b",
     "blocks": ["fh_py_call", "fh_py_print", "fh_for_each"]},
    {"id": "variable", "name": "变量", "colour": "#d97706",
     "blocks": ["fh_var_create", "fh_var_set", "fh_var_change", "fh_var_get"]},
]

# 积木定义表：kind=statement/value/hat；fields=允许的字段；inputs=允许的输入
# （v=value 表达式 / s=语句栈）。校验与生成都以这张表为准。
BLOCK_TYPES: dict[str, dict[str, Any]] = {
    "fh_event_start": {"kind": "hat", "fields": [], "inputs": {"DO": "s"}},
    "fh_move": {"kind": "statement", "fields": [], "inputs": {"STEPS": "v"}},
    "fh_turn": {"kind": "statement", "fields": [], "inputs": {"DEG": "v"}},
    "fh_goto_xy": {"kind": "statement", "fields": [], "inputs": {"X": "v", "Y": "v"}},
    "fh_change_x": {"kind": "statement", "fields": [], "inputs": {"DX": "v"}},
    "fh_change_y": {"kind": "statement", "fields": [], "inputs": {"DY": "v"}},
    "fh_point": {"kind": "statement", "fields": [], "inputs": {"DEG": "v"}},
    "fh_say": {"kind": "statement", "fields": [], "inputs": {"TEXT": "v"}},
    "fh_say_for": {"kind": "statement", "fields": [], "inputs": {"TEXT": "v", "SECONDS": "v"}},
    "fh_size": {"kind": "statement", "fields": [], "inputs": {"SIZE": "v"}},
    "fh_show": {"kind": "statement", "fields": [], "inputs": {}},
    "fh_hide": {"kind": "statement", "fields": [], "inputs": {}},
    "fh_color": {"kind": "statement", "fields": [], "inputs": {"COLOR": "v"}},
    "fh_clear": {"kind": "statement", "fields": [], "inputs": {}},
    "fh_pen_down": {"kind": "statement", "fields": [], "inputs": {}},
    "fh_pen_up": {"kind": "statement", "fields": [], "inputs": {}},
    "fh_beep": {"kind": "statement", "fields": [], "inputs": {}},
    "fh_py_print": {"kind": "statement", "fields": [], "inputs": {"VALUE": "v"}},
    "fh_for_each": {"kind": "statement", "fields": ["VAR"],
                    "inputs": {"ITER": "v", "DO": "s"}},
    "fh_py_call": {"kind": "value", "fields": ["FN"],
                   "inputs": {"A": "v", "B": "v"}},
    "fh_repeat": {"kind": "statement", "fields": [],
                  "inputs": {"TIMES": "v", "DO": "s"}},
    "fh_if": {"kind": "statement", "fields": [],
              "inputs": {"COND": "v", "DO": "s"}},
    "fh_if_else": {"kind": "statement", "fields": [],
                   "inputs": {"COND": "v", "DO": "s", "ELSE": "s"}},
    "fh_wait": {"kind": "statement", "fields": [], "inputs": {"SECONDS": "v"}},
    "fh_sense_x": {"kind": "value", "fields": [], "inputs": {}},
    "fh_sense_y": {"kind": "value", "fields": [], "inputs": {}},
    "fh_sense_heading": {"kind": "value", "fields": [], "inputs": {}},
    "fh_number": {"kind": "value", "fields": ["NUM"], "inputs": {}},
    "fh_text": {"kind": "value", "fields": ["TEXT"], "inputs": {}},
    "fh_arith": {"kind": "value", "fields": ["OP"],
                 "inputs": {"A": "v", "B": "v"}},
    "fh_random": {"kind": "value", "fields": [],
                  "inputs": {"A": "v", "B": "v"}},
    "fh_join": {"kind": "value", "fields": [],
                "inputs": {"A": "v", "B": "v"}},
    "fh_touching_edge": {"kind": "value", "fields": [], "inputs": {}},
    "fh_compare": {"kind": "value", "fields": ["OP"],
                   "inputs": {"A": "v", "B": "v"}},
    "fh_var_create": {"kind": "statement", "fields": ["VAR"],
                      "inputs": {"VALUE": "v"}},
    "fh_var_set": {"kind": "statement", "fields": ["VAR"],
                   "inputs": {"VALUE": "v"}},
    "fh_var_change": {"kind": "statement", "fields": ["VAR"],
                      "inputs": {"VALUE": "v"}},
    "fh_var_get": {"kind": "value", "fields": ["VAR"], "inputs": {}},
}

# 生成代码自带的最小运行时：只往 stdout 打 FH: 指令，前端 canvas 回放。
# 不 import 项目代码、不碰文件/网络，能直接在 Forgehand 的项目沙箱里跑。
RUNTIME_PRELUDE = '''# -*- coding: utf-8 -*-
"""Forgehand 图形化积木生成代码 · 由 /api/graphical/generate 生成。"""
import json as _fh_json
import math as _fh_math
import sys as _fh_sys


class _ForgehandStage:
    """积木运行时：把动作记录成指令，渲染交给工作台右侧 canvas。"""
    COLORS = ("#f59e0b", "#60a5fa", "#a78bfa", "#fb923c", "#fb7185",
              "#34d399", "#e05a47", "#38a3a5")

    def __init__(self):
        self.x = 0.0
        self.y = 0.0
        self.heading = 0.0
        self.visible = True
        self.pen = True
        self.size = 9.0
        self.pen_color = self.COLORS[0]
        self.vars = {}

    def _emit(self, op, line=0, **kw):
        data = {"op": op, "line": line, "x": round(self.x, 2),
                "y": round(self.y, 2), "heading": round(self.heading, 2),
                "visible": self.visible, "pen": self.pen, "size": round(self.size, 2),
                "color": self.pen_color, "vars": dict(self.vars)}
        data.update(kw)
        _fh_sys.stdout.write("FH:" + _fh_json.dumps(data, ensure_ascii=False) + "\\n")
        _fh_sys.stdout.flush()

    def move(self, steps, line=0):
        rad = _fh_math.radians(self.heading)
        self.x += float(steps) * _fh_math.cos(rad)
        self.y += float(steps) * _fh_math.sin(rad)
        self._emit("move", line=line, steps=round(float(steps), 2))

    def turn(self, deg, line=0):
        self.heading = (self.heading + float(deg)) % 360
        self._emit("turn", line=line, deg=round(float(deg), 2))

    def goto(self, x, y, line=0):
        self.x, self.y = float(x), float(y)
        self._emit("goto", line=line)

    def change_x(self, dx, line=0):
        self.x += float(dx)
        self._emit("move", line=line, steps=0, dx=round(float(dx), 2))

    def change_y(self, dy, line=0):
        self.y += float(dy)
        self._emit("move", line=line, steps=0, dy=round(float(dy), 2))

    def point(self, deg, line=0):
        self.heading = float(deg) % 360
        self._emit("point", line=line)

    def say(self, text, line=0):
        self._emit("say", line=line, text=str(text)[:200])

    def say_for(self, text, seconds, line=0):
        self.say(text, line)
        self.wait(seconds, line)

    def size(self, value, line=0):
        try:
            self.size = max(2.0, min(80.0, float(value)))
        except (TypeError, ValueError):
            self.size = 9.0
        self._emit("size", line=line)

    def clear(self, line=0):
        self._emit("clear", line=line)

    def pen_down(self, line=0):
        self.pen = True
        self._emit("pen_down", line=line)

    def pen_up(self, line=0):
        self.pen = False
        self._emit("pen_up", line=line)

    def beep(self, line=0):
        self._emit("beep", line=line)

    def py_print(self, value, line=0):
        text = str(value)[:200]
        print(text)
        self.say(text, line)

    def touching_edge(self):
        return abs(self.x) > 170 or abs(self.y) > 120

    @staticmethod
    def random(a, b):
        try:
            a, b = int(float(a)), int(float(b))
        except (TypeError, ValueError):
            return 0
        lo, hi = min(a, b), max(a, b)
        return lo + (abs(hash((lo, hi))) % (hi - lo + 1))

    @staticmethod
    def join(a, b):
        return str(a) + str(b)

    def show(self, line=0):
        self.visible = True
        self._emit("show", line=line)

    def hide(self, line=0):
        self.visible = False
        self._emit("hide", line=line)

    def color(self, value, line=0):
        text = str(value)
        self.pen_color = text if text in self.COLORS and text.startswith("#") else self.COLORS[0]
        self._emit("color", line=line)

    def wait(self, seconds, line=0):
        self._emit("wait", line=line, seconds=min(max(float(seconds), 0), 2.0))

    def create_var(self, name, value, line=0):
        self.vars[name] = value
        self._emit("var", line=line, name=name, value=value)

    def set_var(self, name, value, line=0):
        self.vars[name] = value
        self._emit("var", line=line, name=name, value=value)

    def change_var(self, name, delta, line=0):
        old = self.vars.get(name, 0)
        try:
            self.vars[name] = old + delta
        except TypeError:
            self.vars[name] = delta
        self._emit("var", line=line, name=name, value=self.vars[name])

    def get_var(self, name):
        return self.vars.get(name, 0)

    @staticmethod
    def div(a, b):
        try:
            return float(a) / float(b) if float(b) else 0
        except (TypeError, ValueError):
            return 0

    @staticmethod
    def cmp(a, b, op):
        try:
            a, b = float(a), float(b)
        except (TypeError, ValueError):
            a, b = str(a), str(b)
        return {">": lambda: a > b, "<": lambda: a < b,
                "==": lambda: a == b, ">=": lambda: a >= b,
                "<=": lambda: a <= b, "!=": lambda: a != b}.get(
                    op, lambda: False)()

    def finish(self, line=0):
        self._emit("finish", line=line)


fh = _ForgehandStage()
# --- 积木代码开始 ---
'''

PRELUDE_LINES = len(RUNTIME_PRELUDE.splitlines())


class GraphicalError(ValueError):
    """工作区 / 项目数据不合法。"""


# ---------------------------------------------------------------- 校验 / 序列化

def _str_field(value: Any, field: str = "") -> str:
    if not isinstance(value, (str, int, float, bool)):
        raise GraphicalError(f"字段 {field} 类型不合法")
    text = str(value)
    if len(text) > MAX_STRING:
        raise GraphicalError(f"字段 {field} 过长")
    return text


def _number(text: Any, default: float = 0.0) -> float:
    try:
        value = float(text)
    except (TypeError, ValueError):
        return default
    if value != value or value in (float("inf"), float("-inf")):
        return default
    return max(-MAX_NUMBER, min(MAX_NUMBER, value))


def _py_str(text: str) -> str:
    """Python 字符串字面量：json.dumps 的转义与 Python 兼容，且不含换行注入。"""
    return json.dumps(str(text)[:MAX_STRING], ensure_ascii=False)


def _var_name(value: Any) -> str:
    name = _str_field(value, "VAR")
    if not VAR_RE.match(name):
        raise GraphicalError("变量名只能是中英文/数字/下划线，且不以数字开头")
    return name


def _walk(data: Any, seen: list[int]) -> None:
    """递归校验整棵序列化树；只看白名单里的键，其余键忽略。"""
    if not isinstance(data, dict):
        raise GraphicalError("工作区必须是对象")
    seen[0] += 1
    if seen[0] > MAX_BLOCKS:
        raise GraphicalError(f"积木超过 {MAX_BLOCKS} 个")
    if seen[1] > MAX_DEPTH:
        raise GraphicalError(f"嵌套超过 {MAX_DEPTH} 层")
    block_type = data.get("type")
    spec = BLOCK_TYPES.get(block_type)
    if not spec:
        raise GraphicalError(f"未知积木类型: {block_type}")
    fields = data.get("fields") or {}
    if not isinstance(fields, dict):
        raise GraphicalError("fields 必须是对象")
    for key, value in fields.items():
        if key not in spec["fields"]:
            raise GraphicalError(f"积木 {block_type} 不允许字段 {key}")
        text = _str_field(value, key)
        if key == "VAR":
            _var_name(text)
        elif key == "FN" and text not in PY_FUNCTIONS:
            raise GraphicalError("Python 函数不在白名单")
        elif key == "OP" and text not in ARITH_OPS | COMPARE_OPS:
            raise GraphicalError("运算符不合法")
        elif key == "NUM":
            _number(text)
    inputs = data.get("inputs") or {}
    if not isinstance(inputs, dict):
        raise GraphicalError("inputs 必须是对象")
    seen[1] += 1
    try:
        for name, holder in inputs.items():
            kind = spec["inputs"].get(name)
            if not kind:
                raise GraphicalError(f"积木 {block_type} 不允许输入 {name}")
            if not isinstance(holder, dict):
                raise GraphicalError(f"输入 {name} 必须是对象")
            child = holder.get("block") or holder.get("shadow")
            if child is not None:
                spec_child = BLOCK_TYPES.get(child.get("type", ""))
                if not spec_child:
                    raise GraphicalError(f"未知积木类型: {child.get('type')}")
                if kind == "v" and spec_child["kind"] != "value":
                    raise GraphicalError(f"输入 {name} 需要表达式积木")
                if kind == "s" and spec_child["kind"] == "value":
                    raise GraphicalError(f"输入 {name} 需要语句积木")
                _walk(child, seen)
    finally:
        seen[1] -= 1
    nxt = data.get("next")
    if isinstance(nxt, dict):
        child = nxt.get("block") or nxt.get("shadow")
        if child is not None:
            _walk(child, seen)


def validate_workspace(workspace: Any) -> dict[str, Any]:
    """校验 Blockly.serialization.workspaces.save() 的输出，原样返回。"""
    if not isinstance(workspace, dict):
        raise GraphicalError("工作区必须是对象")
    if len(json.dumps(workspace, ensure_ascii=False)) > MAX_PROJECT_BYTES:
        raise GraphicalError("工作区过大")
    blocks = workspace.get("blocks")
    if not isinstance(blocks, dict):
        raise GraphicalError("缺少 blocks")
    top = blocks.get("blocks", [])
    if not isinstance(top, list):
        raise GraphicalError("blocks.blocks 必须是数组")
    variables = workspace.get("variables", [])
    if not isinstance(variables, list) or len(variables) > 100:
        raise GraphicalError("variables 不合法")
    seen = [0, 0]   # [块总数, 当前嵌套深度]；必须跨顶层块共享，否则上限形同虚设
    for item in top:
        _walk(item, seen)
    return workspace


def serialize_workspace(workspace: Any) -> str:
    """规范化序列化：校验 + 稳定 JSON（保存/加载/示例统一入口）。"""
    return json.dumps(validate_workspace(workspace), ensure_ascii=False,
                      sort_keys=True, separators=(",", ":"))


# ---------------------------------------------------------------- Python 生成

def _input_block(block: dict, name: str) -> dict | None:
    holder = (block.get("inputs") or {}).get(name) or {}
    if not isinstance(holder, dict):
        return None
    child = holder.get("block") or holder.get("shadow")
    return child if isinstance(child, dict) else None


def _value(block: dict, name: str) -> str:
    child = _input_block(block, name)
    return _gen_value(child) if child else "0"


def _gen_value(block: dict | None) -> str:
    """表达式积木 → Python 表达式（只产生白名单里的调用与字面量）。"""
    if not block:
        return "0"
    kind = block.get("type", "")
    fields = block.get("fields") or {}
    if kind == "fh_number":
        number = _number(fields.get("NUM"))
        return str(int(number)) if number.is_integer() else repr(number)
    if kind == "fh_text":
        return _py_str(_str_field(fields.get("TEXT", ""), "TEXT"))
    if kind == "fh_var_get":
        return f"fh.get_var({_py_str(_var_name(fields.get('VAR', 'x')))})"
    if kind in ("fh_sense_x", "fh_sense_y", "fh_sense_heading"):
        return {"fh_sense_x": "fh.x", "fh_sense_y": "fh.y",
                "fh_sense_heading": "fh.heading"}[kind]
    if kind == "fh_arith":
        op = _str_field(fields.get("OP", "+"), "OP")
        if op not in ARITH_OPS:
            op = "+"
        left, right = _value(block, "A"), _value(block, "B")
        if op == "/":
            return f"fh.div({left}, {right})"
        return f"({left} {op} {right})"
    if kind == "fh_random":
        return f"fh.random({_value(block, 'A')}, {_value(block, 'B')})"
    if kind == "fh_join":
        return f"fh.join({_value(block, 'A')}, {_value(block, 'B')})"
    if kind == "fh_touching_edge":
        return "fh.touching_edge()"
    if kind == "fh_py_call":
        fn = _str_field(fields.get("FN", ""), "FN")
        if fn not in PY_FUNCTIONS:
            raise GraphicalError("Python 函数不在白名单")
        args = []
        for name in ("A", "B"):
            child = _input_block(block, name)
            if child is not None:
                args.append(_gen_value(child))
        lo, hi = PY_FUNCTIONS[fn]
        if not lo <= len(args) <= hi:
            raise GraphicalError(f"{fn} 需要 {lo}-{hi} 个参数，现在 {len(args)} 个")
        return f"{fn}({', '.join(args)})"
    if kind == "fh_compare":
        op = _str_field(fields.get("OP", ">"), "OP")
        if op not in COMPARE_OPS:
            op = "=="
        return f"fh.cmp({_value(block, 'A')}, {_value(block, 'B')}, {_py_str(op)})"
    return "0"


def _line_no(out: list[str]) -> int:
    return PRELUDE_LINES + len(out) + 1


def _emit(out: list[str], indent: int, code: str) -> None:
    out.append("    " * indent + code + f"  # L{_line_no(out)}")


def _chain(block: dict, indent: int, out: list[str]) -> None:
    """堆叠链（next）+ 语句栈（inputs.DO）都展开。"""
    current: dict | None = block
    while current:
        _gen_statement(current, indent, out)
        holder = current.get("next") or {}
        current = (holder.get("block") or holder.get("shadow")
                   if isinstance(holder, dict) else None)


def _stack(block: dict, name: str, indent: int, out: list[str]) -> None:
    child = _input_block(block, name)
    if child:
        _chain(child, indent, out)
    else:
        out.append("    " * indent + "pass")


def _gen_statement(block: dict, indent: int, out: list[str]) -> None:
    kind = block.get("type", "")
    fields = block.get("fields") or {}
    line = _line_no(out)
    if kind == "fh_event_start":
        _stack(block, "DO", indent, out)
    elif kind in ("fh_move", "fh_turn", "fh_say", "fh_show", "fh_hide",
                  "fh_color", "fh_wait", "fh_say_for", "fh_size", "fh_clear",
                  "fh_pen_down", "fh_pen_up", "fh_beep", "fh_goto_xy",
                  "fh_change_x", "fh_change_y", "fh_point"):
        call = {
            "fh_move": ("move", _value(block, "STEPS")),
            "fh_turn": ("turn", _value(block, "DEG")),
            "fh_say": ("say", _value(block, "TEXT")),
            "fh_say_for": ("say_for", _value(block, "TEXT") + ", " + _value(block, "SECONDS")),
            "fh_size": ("size", _value(block, "SIZE")),
            "fh_goto_xy": ("goto", _value(block, "X") + ", " + _value(block, "Y")),
            "fh_change_x": ("change_x", _value(block, "DX")),
            "fh_change_y": ("change_y", _value(block, "DY")),
            "fh_point": ("point", _value(block, "DEG")),
            "fh_color": ("color", _value(block, "COLOR")),
            "fh_wait": ("wait", f"min({_value(block, 'SECONDS')}, {MAX_WAIT})"),
            "fh_show": ("show", ""), "fh_hide": ("hide", ""),
            "fh_clear": ("clear", ""), "fh_pen_down": ("pen_down", ""),
            "fh_pen_up": ("pen_up", ""), "fh_beep": ("beep", ""),
        }[kind]
        arg = call[1] + (", " if call[1] else "") + f"line={line}"
        _emit(out, indent, f"fh.{call[0]}({arg})")
    elif kind == "fh_repeat":
        _emit(out, indent,
              f"for _fh_i{indent} in range(min({MAX_REPEAT}, max(0, int({_value(block, 'TIMES')})))):")
        _stack(block, "DO", indent + 1, out)
    elif kind == "fh_if":
        _emit(out, indent, f"if bool({_value(block, 'COND')}):")
        _stack(block, "DO", indent + 1, out)
    elif kind == "fh_if_else":
        _emit(out, indent, f"if bool({_value(block, 'COND')}):")
        _stack(block, "DO", indent + 1, out)
        out.append("    " * indent + "else:")
        _stack(block, "ELSE", indent + 1, out)
    elif kind == "fh_py_print":
        _emit(out, indent, f"fh.py_print({_value(block, 'VALUE')}, line={line})")
    elif kind == "fh_for_each":
        var = _py_str(_var_name(fields.get("VAR", "item")))
        item = f"_fh_item{indent}"
        _emit(out, indent, f"for {item} in {_value(block, 'ITER')}:")
        _emit(out, indent + 1, f"fh.set_var({var}, {item}, line={line})")
        _stack(block, "DO", indent + 1, out)
    elif kind in ("fh_var_create", "fh_var_set", "fh_var_change"):
        method = {"fh_var_create": "create_var", "fh_var_set": "set_var",
                  "fh_var_change": "change_var"}[kind]
        name = _py_str(_var_name(fields.get("VAR", "score")))
        _emit(out, indent, f"fh.{method}({name}, {_value(block, 'VALUE')}, line={line})")
    # 值积木出现在语句位置：忽略（不产生代码），不抛错（工作区允许误拖）。


def generate_python(workspace: Any) -> str:
    """工作区 JSON → 自包含 Python 源码（后端权威生成器）。"""
    data = validate_workspace(workspace)
    out: list[str] = []
    for block in data["blocks"]["blocks"]:
        spec = BLOCK_TYPES.get(block.get("type", ""), {})
        if spec.get("kind") in ("hat", "statement"):
            _chain(block, 0, out)
    if not out:
        out.append("pass")
    _emit(out, 0, "fh.finish()")
    return RUNTIME_PRELUDE + "\n".join(out) + "\n"


def _jsonable(value: Any) -> Any:
    """Python 的 NaN/Infinity 不是合法 JSON，回放前归一成 0。"""
    if isinstance(value, float) and (value != value or value in (float("inf"), float("-inf"))):
        return 0.0
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_jsonable(v) for v in value]
    return value


def parse_instructions(stdout: str) -> list[dict[str, Any]]:
    """从运行时 stdout 提取 FH: 指令（忽略其它输出，防伪造指令注入页面）。"""
    result: list[dict[str, Any]] = []
    for raw in str(stdout or "").splitlines():
        if not raw.startswith("FH:"):
            continue
        try:
            item = json.loads(raw[3:])
        except (ValueError, TypeError):
            continue
        if isinstance(item, dict) and isinstance(item.get("op"), str):
            result.append(_jsonable(item))
        if len(result) >= 2000:
            break
    return result


# ---------------------------------------------------------------- 项目存取

def safe_name(name: Any) -> str:
    text = str(name or "").strip()
    if not NAME_RE.match(text):
        raise GraphicalError("项目名只能是中英文/数字/_-，长度 1-48")
    return text


def project_dir(project: Path) -> Path:
    return Path(project).resolve() / GRAPHICAL_DIR


def project_path(project: Path, name: Any, suffix: str = ".json") -> Path:
    """路径安全：固定目录 + 文件名白名单 + realpath 复核，杜绝 ../ 与绝对路径。"""
    safe = safe_name(name)
    if suffix not in (".json", ".py"):
        raise GraphicalError("不支持的文件类型")
    root = Path(project).resolve()
    base = project_dir(project).resolve()
    if root not in base.parents or base == root:
        raise GraphicalError("图形化目录越界或为符号链接")
    target = (base / (safe + suffix)).resolve()
    if base not in target.parents or target.parent != base:
        raise GraphicalError("路径越界")
    return target


def list_projects(project: Path) -> list[dict[str, str]]:
    base = project_dir(project)
    if not base.is_dir():
        return []
    items = []
    for path in sorted(base.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            items.append({"name": data.get("name", path.stem),
                          "title": str(data.get("title", path.stem)),
                          "updated": str(data.get("updated", ""))})
        except (OSError, ValueError):
            continue
    return items


def save_project(project: Path, name: Any, workspace: Any,
                 title: str = "") -> dict[str, Any]:
    """保存工作区 + 同步写出生成的 .py（项目序列化 + 代码生成一步完成）。"""
    import time

    safe = safe_name(name)
    code = generate_python(workspace)
    payload = {"version": 1, "name": safe,
               "title": _str_field(title, "title") or safe,
               "updated": time.strftime("%Y-%m-%d %H:%M:%S"),
               "workspace": validate_workspace(workspace), "code": code}
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if len(text.encode("utf-8")) > MAX_PROJECT_BYTES:
        raise GraphicalError("项目过大")
    json_path = project_path(project, safe)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(text, encoding="utf-8")
    project_path(project, safe, ".py").write_text(code, encoding="utf-8")
    return {"ok": True, "name": safe, "code": code,
            "path": json_path.relative_to(Path(project).resolve()).as_posix()}


def load_project(project: Path, name: Any) -> dict[str, Any]:
    path = project_path(project, name)
    if not path.is_file():
        raise GraphicalError("项目不存在")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("version") != 1:
        raise GraphicalError("项目格式不认识")
    workspace = validate_workspace(data.get("workspace"))
    return {"ok": True, "name": safe_name(data.get("name", name)),
            "title": str(data.get("title", "")),
            "workspace": workspace,
            "code": data.get("code") or generate_python(workspace)}


def delete_project(project: Path, name: Any) -> bool:
    safe = safe_name(name)
    removed = False
    for suffix in (".json", ".py"):
        path = project_path(project, safe, suffix)
        if path.is_file():
            path.unlink()
            removed = True
    return removed


# ---------------------------------------------------------------- 示例项目

def _b(kind: str, fields: dict | None = None, inputs: dict | None = None,
       nxt: dict | None = None) -> dict:
    """构造一个 Blockly 序列化块（id 用序号，稳定且无需随机）。"""
    block: dict[str, Any] = {"type": kind, "id": f"b{_b.counter}"}
    _b.counter += 1
    if fields:
        block["fields"] = fields
    if inputs:
        block["inputs"] = {key: {"block": value} if isinstance(value, dict)
                           else value for key, value in inputs.items()}
    if nxt:
        block["next"] = {"block": nxt}
    return block


_b.counter = 0  # type: ignore[attr-defined]


def _num(value: float) -> dict:
    return _b("fh_number", {"NUM": str(value)})


def _text(value: str) -> dict:
    return _b("fh_text", {"TEXT": value})


def _var(value: str) -> dict:
    return _b("fh_var_get", {"VAR": value})


def _ws(top: list[dict]) -> dict:
    return {"blocks": {"blocks": top}, "variables": []}


def _chain_blocks(*blocks: dict) -> dict:
    """把一串语句挂到 next 链上（Scratch 式堆叠）。"""
    for left, right in zip(blocks, blocks[1:]):
        left["next"] = {"block": right}
    return blocks[0]


def _example_draw() -> dict:
    _b.counter = 0  # type: ignore[attr-defined]
    inner = _chain_blocks(
        _b("fh_move", inputs={"STEPS": _var("边长")}),
        _b("fh_turn", inputs={"DEG": _num(90)}),
        _b("fh_color", inputs={"COLOR": _text("#60a5fa")}))
    top = _chain_blocks(
        _b("fh_var_create", {"VAR": "边长"}, {"VALUE": _num(80)}),
        _b("fh_repeat", inputs={"TIMES": _num(4), "DO": inner}),
        _b("fh_say", inputs={"TEXT": _text("画好啦！")}))
    return _ws([_b("fh_event_start", inputs={"DO": top})])


def _example_mole() -> dict:
    _b.counter = 0  # type: ignore[attr-defined]
    inner = _chain_blocks(
        _b("fh_show"),
        _b("fh_move", inputs={"STEPS": _num(60)}),
        _b("fh_turn", inputs={"DEG": _num(45)}),
        _b("fh_say", inputs={"TEXT": _text("地鼠出现！敲它！")}),
        _b("fh_wait", inputs={"SECONDS": _num(0.4)}),
        _b("fh_var_change", {"VAR": "分数"}, {"VALUE": _num(1)}),
        _b("fh_hide"))
    top = _chain_blocks(
        _b("fh_var_create", {"VAR": "分数"}, {"VALUE": _num(0)}),
        _b("fh_repeat", inputs={"TIMES": _num(6), "DO": inner}),
        _b("fh_say", inputs={"TEXT": _text("游戏结束，看看分数变量！")}))
    return _ws([_b("fh_event_start", inputs={"DO": top})])


EXAMPLES = [
    {"id": "draw_square", "title": "画图 · 正方形",
     "description": "重复 4 次：移动 + 转向，还用到了变量「边长」",
     "workspace": _example_draw()},
    {"id": "whack_mole", "title": "打地鼠 · 简单版",
     "description": "重复出现、说话、等待、加分，认识控制与变量",
     "workspace": _example_mole()},
]
def examples() -> list[dict[str, Any]]:
    import copy
    return [{"id": item["id"], "title": item["title"],
             "description": item["description"],
             "workspace": copy.deepcopy(item["workspace"])} for item in EXAMPLES]
def example(item_id: str) -> dict[str, Any]:
    import copy
    for item in EXAMPLES:
        if item["id"] == item_id:
            return {"ok": True, **copy.deepcopy(item)}
    raise GraphicalError("示例不存在")

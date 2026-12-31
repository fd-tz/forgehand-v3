"""图形化生成代码自带的运行时前奏（从 graphical.py 拆出，守住 800 行门禁）。"""
from __future__ import annotations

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
        self.events = {}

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

    @staticmethod
    def list_add(value, item, line=0):
        try:
            value.append(item)
        except (AttributeError, TypeError):
            pass
        return value

    @staticmethod
    def list_get(value, index):
        try:
            return value[int(float(index))]
        except (IndexError, KeyError, TypeError, ValueError):
            return 0

    @staticmethod
    def list_set(value, index, item, line=0):
        try:
            value[int(float(index))] = item
        except (IndexError, KeyError, TypeError, ValueError):
            pass
        return value

    @staticmethod
    def list_remove(value, index, line=0):
        try:
            value.pop(int(float(index)))
        except (IndexError, KeyError, TypeError, ValueError):
            pass
        return value

    @staticmethod
    def list_len(value):
        try:
            return len(value)
        except TypeError:
            return 0

    @staticmethod
    def text_len(value):
        return len(str(value))

    @staticmethod
    def text_find(text, sub):
        return str(text).find(str(sub))

    @staticmethod
    def text_replace(text, old, new):
        return str(text).replace(str(old), str(new))

    @staticmethod
    def text_upper(text):
        return str(text).upper()

    @staticmethod
    def text_lower(text):
        return str(text).lower()

    @staticmethod
    def text_split(text, sep):
        sep = str(sep)
        return str(text).split(sep) if sep else str(text).split()

    @staticmethod
    def math(fn, value):
        try:
            number = float(value)
            return {"sqrt": _fh_math.sqrt, "floor": _fh_math.floor,
                    "ceil": _fh_math.ceil, "sin": _fh_math.sin,
                    "cos": _fh_math.cos, "tan": _fh_math.tan,
                    "log": _fh_math.log, "exp": _fh_math.exp,
                    "fabs": _fh_math.fabs}.get(fn, lambda x: 0)(number)
        except (TypeError, ValueError, OverflowError):
            return 0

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

    @property
    def pi(self):
        return _fh_math.pi

    def on(self, event, fn):
        self.events.setdefault(str(event), []).append(fn)

    def broadcast(self, name, line=0):
        self._emit("broadcast", line=line, name=str(name))
        for fn in list(self.events.get("message:" + str(name), [])):
            try:
                fn()
            except TypeError:
                fn(line)

    def finish(self, line=0):
        self._emit("finish", line=line)


Stage = _ForgehandStage
fh = _ForgehandStage()
# --- 积木代码开始 ---
'''


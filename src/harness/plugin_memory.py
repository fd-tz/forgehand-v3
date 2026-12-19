"""插件只读记忆接口：只给最小摘要，不允许插件直读 .harness。"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from ..core import memory
from .lessons import LessonStore


def snapshot(root: Path, task_id: str = "", max_rounds: int = 5,
             max_lessons: int = 3) -> dict[str, Any]:
    """返回可安全交给插件的摘要（无原文、无完整路径明文）。"""
    root = Path(root)
    rows = memory.rounds(root)
    if task_id:
        rows = [r for r in rows if str(r.get("task_id", "")) == str(task_id)]
    rows = rows[-max(0, int(max_rounds)):]
    lessons = LessonStore(root / ".harness" / "lessons.md").rules()
    return {
        "task_id": task_id,
        "rounds": [{"task_id": r.get("task_id", ""), "round": r.get("round", 0),
                    "ok": bool(r.get("ok")), "reason": r.get("reason", ""),
                    "writes": list(r.get("writes") or [])[:5],
                    "tokens": int(r.get("tokens", 0) or 0)}
                   for r in rows],
        "rules": [item.rule[:200] for item in lessons[:max(0, int(max_lessons))]],
        "counts": memory.describe(root),
    }

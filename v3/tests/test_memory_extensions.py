"""Memory extensions: group blackboard, plugin read-only snapshot, autopilot WAL."""
from __future__ import annotations

import json
from pathlib import Path


def test_group_memory_keeps_board_and_private_roles():
    from src.harness.chat_bus import GroupChatMemory

    group = GroupChatMemory(keep_recent=2)
    group.blackboard.add("decision", "先修验收再换壳", "v3/dev.8")
    group.append("Coder", "我先跑测试", "chat")
    group.append("Tester", "测试已通过", "chat")
    group.private_append("Coder", "草稿：先改 memory.py")
    text = group.summary()
    assert "公共黑板" in text and "先修验收再换壳" in text
    assert "草稿" in group.private_summary("Coder")
    assert "草稿" not in group.private_summary("Tester")


def test_plugin_memory_snapshot_is_read_only_summary(tmp_path: Path):
    from src.core import memory
    from src.harness import plugin_memory
    from src.harness.lessons import LessonStore

    record = memory.build_round_record(
        task_id="T-1", round_no=1, ok=True, reason="", segments="G01 WRITE×1",
        writes=["src/a.py"], thinking="secret full text", verify="OK",
        assert_line="", tokens=10, elapsed_ms=5)
    memory.append_round(tmp_path, record)
    LessonStore(tmp_path / ".harness" / "lessons.md").add_rule(
        "先看失败行再改", trigger="pytest", confidence=0.9)
    snap = plugin_memory.snapshot(tmp_path, "T-1")
    assert snap["task_id"] == "T-1"
    assert snap["rounds"][0]["writes"] == ["src/a.py"]
    assert snap["rules"] and "先看失败行再改" in snap["rules"][0]
    assert "secret full text" not in json.dumps(snap, ensure_ascii=False)


def test_autopilot_wal_is_append_only(tmp_path: Path):
    from src.harness import autopilot

    autopilot._wal_append(tmp_path, {"id": "T-1", "status": "done"})
    autopilot._wal_append(tmp_path, {"id": "T-2", "status": "blocked"})
    rows = [json.loads(x) for x in (tmp_path / ".harness" / "autopilot_wal.jsonl")
            .read_text(encoding="utf-8").splitlines()]
    assert [r["id"] for r in rows] == ["T-1", "T-2"]
    assert all("ts" in r for r in rows)

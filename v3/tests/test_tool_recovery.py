"""Tool-call pairing regression: aborted step still closes every tool_call."""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest


def _loop(tmp_path):
    from src.core.config import DEFAULT_CONFIG
    from src.harness.loop import RalphLoop

    conf = json.loads(json.dumps(DEFAULT_CONFIG))
    conf["workspace"] = "./.worktrees/tool-recovery"
    (tmp_path / "prompt.md").write_text("x", encoding="utf-8")
    return RalphLoop(conf, tmp_path, "sk-test", prompt_path=tmp_path / "prompt.md")


def test_aborted_tool_batch_records_all_results(tmp_path):
    loop = _loop(tmp_path)
    loop._consume_self_proof = lambda args: (_ for _ in ()).throw(
        RuntimeError("self proof failed"))
    result = SimpleNamespace(content="", tool_calls=[
        {"id": "c1", "name": "read_file", "arguments": '{"path":"a"}'},
        {"id": "c2", "name": "read_file", "arguments": '{"path":"b"}'},
    ])
    with pytest.raises(RuntimeError):
        loop._append_official_tool_call(result, SimpleNamespace(role="Coder"))
    tool_ids = [m.get("tool_call_id") for m in loop.history if m["role"] == "tool"]
    assert tool_ids == ["c1", "c2"]
    assert loop.history[0]["role"] == "assistant"
    assert len(loop.history[0]["tool_calls"]) == 2

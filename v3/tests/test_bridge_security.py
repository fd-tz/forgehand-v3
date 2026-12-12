"""v3 bridge security regression: long lines are bounded, errors don't echo."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_long_line_rejected_and_connection_survives():
    proc = subprocess.Popen(
        [sys.executable, "-m", "v3.engine.bridge"],
        cwd=str(ROOT), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.PIPE, text=True, encoding="utf-8",
    )
    try:
        payload = json.dumps({"id": 1, "method": "x" * (2 * 1024 * 1024)})
        proc.stdin.write(payload + "\n")
        proc.stdin.flush()
        reply = json.loads(proc.stdout.readline())
        assert reply["ok"] is False
        assert reply["error"]["code"] == "line_too_long"
        assert "x" * 100 not in json.dumps(reply)
        proc.stdin.write('{"id":2,"method":"ping"}\n')
        proc.stdin.flush()
        pong = json.loads(proc.stdout.readline())
        assert pong["ok"] is True and pong["result"]["pong"] is True
        proc.stdin.write('{"id":3,"method":"' + "y" * 1000 + '"}\n')
        proc.stdin.flush()
        bad = json.loads(proc.stdout.readline())
        assert bad["error"]["code"] == "bad_request"
        assert "y" * 100 not in json.dumps(bad)
    finally:
        proc.kill()
        proc.wait(timeout=5)


def test_ui_start_does_not_return_token(monkeypatch):
    from v3.engine import bridge

    class FakeServer:
        url = "http://127.0.0.1:9999/"
        auth_required = True
        auth_token = "secret-token"

        def logs(self, after):
            return []

        def stop(self):
            pass

    monkeypatch.setattr(bridge, "_build_server", lambda root, project: FakeServer())
    monkeypatch.setattr(bridge, "_server", None)
    monkeypatch.setattr(bridge, "_warm_started", False)
    result = bridge.handle("ui.start", {"root": str(ROOT), "project": str(ROOT)})
    assert "token" not in result
    assert result["url"] == FakeServer.url

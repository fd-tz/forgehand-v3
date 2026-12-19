"""v3 engine bridge protocol regression tests (stdio fallback)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _start():
    return subprocess.Popen(
        [sys.executable, "-u", "-m", "v3.engine.bridge"],
        cwd=ROOT,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )


def _send(proc, payload):
    proc.stdin.write(json.dumps(payload) + "\n")
    proc.stdin.flush()
    return json.loads(proc.stdout.readline())


def test_ping_and_version():
    proc = _start()
    try:
        pong = _send(proc, {"id": 1, "method": "ping", "params": {}})
        assert pong["ok"] is True
        assert pong["result"]["pong"] is True
        version = _send(proc, {"id": 2, "method": "version", "params": {}})
        assert version["result"]["protocol"] == 1
    finally:
        proc.kill()
        proc.wait(timeout=5)


def test_unknown_method_is_structured_error():
    proc = _start()
    try:
        reply = _send(proc, {"id": 3, "method": "nope", "params": {}})
        assert reply["ok"] is False
        assert reply["id"] == 3
        assert reply["error"]["code"] == "bad_request"
    finally:
        proc.kill()
        proc.wait(timeout=5)


def test_bad_json_does_not_kill_loop():
    proc = _start()
    try:
        proc.stdin.write("{not json}\n")
        proc.stdin.flush()
        reply = json.loads(proc.stdout.readline())
        assert reply["ok"] is False
        pong = _send(proc, {"id": 4, "method": "ping", "params": {}})
        assert pong["result"]["pong"] is True
    finally:
        proc.kill()
        proc.wait(timeout=5)


def test_shutdown_is_clean():
    proc = _start()
    try:
        reply = _send(proc, {"id": 5, "method": "shutdown", "params": {}})
        assert reply["result"]["bye"] is True
        assert proc.wait(timeout=5) == 0
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)

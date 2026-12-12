"""v3 LSP client regression: fake stdio server, no external language server."""
from __future__ import annotations

import sys
from pathlib import Path

from src.harness import lsp

FAKE = r'''
import json, sys
def read():
    headers = {}
    while True:
        line = sys.stdin.buffer.readline()
        if not line:
            return None
        if line in (b"\r\n", b"\n"):
            break
        k, v = line.decode().split(":", 1)
        headers[k.lower()] = v.strip()
    body = sys.stdin.buffer.read(int(headers["content-length"]))
    return json.loads(body)
def send(obj):
    data = json.dumps(obj).encode()
    sys.stdout.buffer.write(b"Content-Length: " + str(len(data)).encode() + b"\r\n\r\n" + data)
    sys.stdout.buffer.flush()
while True:
    msg = read()
    if msg is None:
        break
    method = msg.get("method")
    if "id" in msg:
        if method == "initialize":
            send({"jsonrpc": "2.0", "id": msg["id"], "result": {"capabilities": {}}})
        elif method == "textDocument/completion":
            send({"jsonrpc": "2.0", "id": msg["id"], "result": {"isIncomplete": False,
                "items": [{"label": "alpha", "kind": 3, "detail": "fake function"},
                          {"label": "beta", "kind": 6}]}})
        elif method == "shutdown":
            send({"jsonrpc": "2.0", "id": msg["id"], "result": None})
    elif method == "exit":
        break
'''


def _server(tmp_path: Path) -> dict:
    script = tmp_path / "fake_lsp.py"
    script.write_text(FAKE, encoding="utf-8")
    return {"lsp": {"servers": {"python": {
        "command": [sys.executable, str(script)], "language_id": "python"}}}}


def test_fake_lsp_completion(tmp_path: Path):
    root = tmp_path / "proj"
    root.mkdir()
    file = root / "main.py"
    file.write_text("al\n", encoding="utf-8")
    data = lsp.complete(root, _server(tmp_path), str(file), "al\n", 0, 2)
    assert data["ok"] is True
    assert data["language"] == "python"
    assert [item["label"] for item in data["items"]] == ["alpha", "beta"]
    assert data["items"][0]["insert"] == "alpha"


def test_status_reports_command(tmp_path: Path):
    data = lsp.status(tmp_path, _server(tmp_path))
    assert data["servers"]["python"]["available"] is True
    assert "fake_lsp.py" in data["servers"]["python"]["command"]

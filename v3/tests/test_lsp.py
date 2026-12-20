"""v3 LSP client regression: fake stdio server, no external language server."""
from __future__ import annotations

import sys
import threading
from pathlib import Path

from src.harness import lsp

FAKE = r'''
import json, sys, time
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
            time.sleep(0.05)
            send({"jsonrpc": "2.0", "id": msg["id"], "result": {"isIncomplete": False,
                "items": [{"label": "alpha", "kind": 3, "detail": "fake function"},
                          {"label": "beta", "kind": 6}]}})
        elif method == "textDocument/definition":
            send({"jsonrpc": "2.0", "id": msg["id"], "result": [{"uri": "file:///tmp/def.py",
                "range": {"start": {"line": 2, "character": 1}, "end": {"line": 2, "character": 4}}}]})
        elif method == "textDocument/hover":
            send({"jsonrpc": "2.0", "id": msg["id"], "result": {"contents": {"kind": "markdown",
                "value": "**alpha** function"}}})
        elif method == "textDocument/diagnostic":
            send({"jsonrpc": "2.0", "id": msg["id"], "result": {"kind": "full", "items": [
                {"range": {"start": {"line": 0, "character": 0}, "end": {"line": 0, "character": 2}},
                 "severity": 1, "message": "fake problem", "source": "fake"}]}})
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


def test_fake_lsp_completion(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(lsp, "ALLOWED_SERVERS", {"python.exe", "python"})
    root = tmp_path / "proj"
    root.mkdir()
    file = root / "main.py"
    file.write_text("al\n", encoding="utf-8")
    data = lsp.complete(root, _server(tmp_path), str(file), "al\n", 0, 2)
    assert data["ok"] is True
    assert data["language"] == "python"
    assert [item["label"] for item in data["items"]] == ["alpha", "beta"]
    assert data["items"][0]["insert"] == "alpha"


def test_status_reports_command(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(lsp, "ALLOWED_SERVERS", {"python.exe", "python"})
    data = lsp.status(tmp_path, _server(tmp_path))
    assert data["servers"]["python"]["available"] is True
    assert "fake_lsp.py" in data["servers"]["python"]["command"]


def test_concurrent_completion_requests_do_not_cross(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(lsp, "ALLOWED_SERVERS", {"python.exe", "python"})
    root = tmp_path / "proj"
    root.mkdir()
    file = root / "main.py"
    file.write_text("al\n", encoding="utf-8")
    env = _server(tmp_path)
    spec = env["lsp"]["servers"]["python"]
    client = lsp.LspClient(spec["command"], root)
    try:
        client.initialize(root)
        results = []
        errors = []

        def run():
            try:
                results.append(client.completion(file, "al\n", 0, 2, "python"))
            except Exception as exc:  # noqa: BLE001
                errors.append(exc)

        threads = [threading.Thread(target=run) for _ in range(2)]
        for t in threads: t.start()
        for t in threads: t.join(5)
        assert not errors
        assert len(results) == 2
        assert all([x["label"] for x in row] == ["alpha", "beta"] for row in results)
    finally:
        client.close()


def test_shell_command_not_in_allowlist(tmp_path: Path):
    data = lsp.status(tmp_path, {"lsp": {"servers": {"python": {
        "command": ["sh", "-c", "echo nope"], "language_id": "python"}}}})
    assert data["servers"]["python"]["available"] is False


def test_definition_hover_diagnostics(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(lsp, "ALLOWED_SERVERS", {"python.exe", "python"})
    root = tmp_path / "proj"
    root.mkdir()
    file = root / "main.py"
    file.write_text("al\n", encoding="utf-8")
    cfg = _server(tmp_path)
    assert lsp.definition(root, cfg, str(file), "al\n", 0, 1)["items"][0]["line"] == 2
    assert "alpha" in lsp.hover(root, cfg, str(file), "al\n", 0, 1)["text"]
    items = lsp.diagnostics(root, cfg, str(file), "al\n")["items"]
    assert items and items[0]["message"] == "fake problem"

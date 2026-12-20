"""极简 LSP 客户端：stdio + Content-Length JSON-RPC。

只做补全需要的最小闭环：initialize → textDocument/didOpen|didChange →
textDocument/completion → shutdown。没有配置服务器或服务器不可用时返回空，
绝不阻塞编辑器本地补全。
"""
from __future__ import annotations

import json
import queue
import shutil
import subprocess
import threading
import time
from pathlib import Path
from urllib.parse import unquote, urlparse
from typing import Any

DEFAULT_SERVERS: dict[str, dict[str, Any]] = {
    "python": {"command": ["pyright-langserver", "--stdio"], "language_id": "python"},
    "cpp": {"command": ["clangd"], "language_id": "cpp"},
    "html": {"command": ["vscode-html-language-server", "--stdio"], "language_id": "html"},
    "java": {"command": ["jdtls"], "language_id": "java"},
    "javascript": {"command": ["typescript-language-server", "--stdio"],
                   "language_id": "javascript"},
}
SUFFIX_LANG = {
    ".py": "python", ".pyw": "python",
    ".c": "cpp", ".cc": "cpp", ".cpp": "cpp", ".cxx": "cpp",
    ".h": "cpp", ".hh": "cpp", ".hpp": "cpp", ".hxx": "cpp",
    ".html": "html", ".htm": "html",
    ".java": "java",
    ".js": "javascript", ".mjs": "javascript", ".ts": "javascript",
}
KIND = {1: "text", 2: "method", 3: "function", 4: "constructor", 5: "field",
        6: "variable", 7: "class", 8: "interface", 9: "module", 10: "property",
        11: "unit", 12: "value", 13: "enum", 14: "keyword", 15: "snippet",
        16: "color", 17: "file", 18: "reference", 19: "folder", 20: "enum_member",
        21: "constant", 22: "struct", 23: "event", 24: "operator", 25: "type"}
ALLOWED_SERVERS = {
    "pyright-langserver", "pyright-langserver.exe", "clangd", "clangd.exe",
    "vscode-html-language-server", "vscode-html-language-server.exe",
    "jdtls", "jdtls.exe", "typescript-language-server",
    "typescript-language-server.exe", "clangd.cmd", "pyright-langserver.cmd",
}
MAX_TEXT = 1_500_000
_CACHE: dict[tuple[str, str], "LspClient"] = {}


class LspError(RuntimeError):
    pass


def _language(path: str) -> str:
    return SUFFIX_LANG.get(Path(path).suffix.lower(), "")


def _uri_path(uri: str) -> str:
    parsed = urlparse(str(uri or ""))
    if parsed.scheme == "file":
        raw = unquote(parsed.path or "")
        if len(raw) > 2 and raw[0] == "/" and raw[2] == ":":
            raw = raw[1:]
        return raw
    return str(uri or "")


def _server(config: dict, lang: str) -> dict | None:
    block = dict((config.get("lsp") or {}).get("servers") or {})
    spec = block.get(lang) or DEFAULT_SERVERS.get(lang)
    if not isinstance(spec, dict):
        return None
    command = spec.get("command")
    if isinstance(command, str):
        command = [command]
    if not isinstance(command, list) or not command:
        return None
    if not shutil.which(str(command[0])):
        return None
    if Path(str(command[0])).name.lower() not in ALLOWED_SERVERS:
        return None
    return {"command": [str(x) for x in command],
            "language_id": str(spec.get("language_id") or lang)}


class LspClient:
    def __init__(self, command: list[str], cwd: Path) -> None:
        self.proc = subprocess.Popen(
            command, cwd=str(cwd), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, bufsize=0)
        self._queue: queue.Queue[dict] = queue.Queue()
        self._lock = threading.Lock()
        self._next_id = 0
        self._versions: dict[str, int] = {}
        self._closed = False
        self._ready = False
        self._request_lock = threading.Lock()
        self._diagnostics: dict[str, list[dict]] = {}
        self._diag_event = threading.Event()
        self._reader = threading.Thread(target=self._read_loop, daemon=True)
        self._reader.start()

    def _read_loop(self) -> None:
        stream = self.proc.stdout
        if stream is None:
            return
        try:
            while True:
                length = None
                while True:
                    line = stream.readline()
                    if not line:
                        return
                    if line in (b"\r\n", b"\n"):
                        break
                    if line.lower().startswith(b"content-length:"):
                        try:
                            length = int(line.split(b":", 1)[1].strip())
                        except ValueError:
                            return
                if length is None:
                    return
                body = stream.read(length)
                if not body:
                    return
                try:
                    message = json.loads(body.decode("utf-8"))
                except ValueError:
                    continue
                if message.get("method") == "textDocument/publishDiagnostics":
                    params = message.get("params") or {}
                    uri = str(params.get("uri") or "")
                    if uri:
                        self._diagnostics[uri] = list(params.get("diagnostics") or [])
                        self._diag_event.set()
                    continue
                self._queue.put(message)
        finally:
            self._queue.put({"__closed__": True})

    def _send(self, payload: dict) -> None:
        if self._closed or self.proc.stdin is None:
            raise LspError("LSP 已关闭")
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        header = f"Content-Length: {len(data)}\r\n\r\n".encode("ascii")
        with self._lock:
            self.proc.stdin.write(header + data)
            self.proc.stdin.flush()

    def request(self, method: str, params: dict, timeout: float = 5.0) -> Any:
        with self._request_lock:
            self._next_id += 1
            rid = self._next_id
            self._send({"jsonrpc": "2.0", "id": rid, "method": method, "params": params})
            deadline = time.monotonic() + timeout
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise LspError(f"LSP 超时: {method}")
                try:
                    message = self._queue.get(timeout=remaining)
                except queue.Empty as exc:
                    raise LspError(f"LSP 超时: {method}") from exc
                if message.get("__closed__"):
                    raise LspError("LSP 已退出")
                if message.get("id") != rid:
                    continue
                if message.get("error"):
                    raise LspError(str(message["error"].get("message") or "LSP 错误"))
                return message.get("result")

    def notify(self, method: str, params: dict) -> None:
        self._send({"jsonrpc": "2.0", "method": method, "params": params})

    def initialize(self, root: Path) -> None:
        if self._ready:
            return
        self.request("initialize", {
            "processId": None,
            "rootUri": root.resolve().as_uri(),
            "capabilities": {"textDocument": {
                "completion": {"completionItem": {"snippetSupport": True}},
                "hover": {"contentFormat": ["markdown", "plaintext"]},
                "definition": {"linkSupport": False},
                "diagnostic": {"dynamicRegistration": True},
            }},
        }, timeout=8)
        self.notify("initialized", {})
        self._ready = True

    def sync(self, path: Path, text: str, language_id: str) -> None:
        uri = path.resolve().as_uri()
        if uri not in self._versions:
            self._versions[uri] = 1
            self.notify("textDocument/didOpen", {"textDocument": {
                "uri": uri, "languageId": language_id,
                "version": 1, "text": text[:MAX_TEXT]}})
        else:
            self._versions[uri] += 1
            self.notify("textDocument/didChange", {
                "textDocument": {"uri": uri, "version": self._versions[uri]},
                "contentChanges": [{"text": text[:MAX_TEXT]}]})

    def completion(self, path: Path, text: str, line: int, character: int,
                   language_id: str) -> list[dict]:
        self.sync(path, text, language_id)
        result = self.request("textDocument/completion", {
            "textDocument": {"uri": path.resolve().as_uri()},
            "position": {"line": max(0, line), "character": max(0, character)},
        })
        items = result.get("items") if isinstance(result, dict) else result
        rows = []
        for item in items or []:
            if not isinstance(item, dict):
                continue
            label = str(item.get("label") or "").strip()
            if not label:
                continue
            edit = item.get("textEdit") or {}
            insert = str(edit.get("newText") or item.get("insertText") or label)
            rows.append({"label": label[:160], "insert": insert[:4000],
                         "detail": str(item.get("detail") or "")[:300],
                         "kind": KIND.get(item.get("kind"), "text")})
            if len(rows) >= 50:
                break
        return rows

    def _uri(self, path: Path) -> str:
        return path.resolve().as_uri()

    def definition(self, path: Path, text: str, line: int, character: int,
                   language_id: str) -> list[dict]:
        self.sync(path, text, language_id)
        result = self.request("textDocument/definition", {
            "textDocument": {"uri": self._uri(path)},
            "position": {"line": max(0, line), "character": max(0, character)},
        })
        rows = []
        for item in (result if isinstance(result, list) else [result] if result else []):
            if not isinstance(item, dict):
                continue
            uri = str(item.get("uri") or item.get("targetUri") or "")
            rng = item.get("range") or item.get("targetSelectionRange") or {}
            start = rng.get("start") or {}
            if not uri:
                continue
            rows.append({"uri": uri, "path": _uri_path(uri),
                         "line": int(start.get("line") or 0),
                         "character": int(start.get("character") or 0)})
            if len(rows) >= 20:
                break
        return rows

    def hover(self, path: Path, text: str, line: int, character: int,
              language_id: str) -> str:
        self.sync(path, text, language_id)
        result = self.request("textDocument/hover", {
            "textDocument": {"uri": self._uri(path)},
            "position": {"line": max(0, line), "character": max(0, character)},
        })
        if not isinstance(result, dict):
            return ""
        contents = result.get("contents")
        if isinstance(contents, dict):
            contents = contents.get("value") or ""
        if isinstance(contents, list):
            parts = []
            for x in contents:
                parts.append(str(x.get("value") if isinstance(x, dict) else x))
            contents = "\n".join(parts)
        return str(contents or "").strip()[:4000]

    def diagnostics(self, path: Path, text: str, language_id: str) -> list[dict]:
        self.sync(path, text, language_id)
        uri = self._uri(path)
        result = None
        try:
            result = self.request("textDocument/diagnostic", {
                "textDocument": {"uri": uri}}, timeout=1.2)
        except Exception:
            result = None
        items = []
        if isinstance(result, dict):
            items = list(result.get("items") or [])
        if not items:
            self._diag_event.clear()
            self._diag_event.wait(timeout=0.45)
            items = list(self._diagnostics.get(uri) or [])
        rows = []
        for item in items:
            if not isinstance(item, dict):
                continue
            rng = item.get("range") or {}
            start = rng.get("start") or {}
            end = rng.get("end") or {}
            rows.append({"line": int(start.get("line") or 0),
                         "character": int(start.get("character") or 0),
                         "end_line": int(end.get("line") or 0),
                         "end_character": int(end.get("character") or 0),
                         "severity": int(item.get("severity") or 1),
                         "message": str(item.get("message") or "")[:1000],
                         "source": str(item.get("source") or "lsp")})
        return rows[:100]

    def close(self) -> None:
        if self._closed:
            return
        try:
            if self.proc.poll() is None:
                self.request("shutdown", {}, timeout=1)
                self.notify("exit", {})
        except Exception:
            pass
        finally:
            self._closed = True
        try:
            self.proc.terminate()
            self.proc.wait(timeout=1)
        except Exception:
            try:
                self.proc.kill()
            except Exception:
                pass


def _client(root: Path, config: dict, lang: str) -> LspClient | None:
    spec = _server(config, lang)
    if not spec:
        return None
    key = (str(root.resolve()), lang)
    client = _CACHE.get(key)
    if client is not None and client.proc.poll() is None:
        return client
    try:
        client = LspClient(spec["command"], root)
        client.initialize(root)
    except Exception:
        if client:
            client.close()
        return None
    _CACHE[key] = client
    return client


def status(root: Path, config: dict) -> dict:
    rows = {}
    for lang in DEFAULT_SERVERS:
        spec = _server(config, lang)
        rows[lang] = {"available": bool(spec),
                      "command": " ".join(spec["command"]) if spec else ""}
    return {"ok": True, "servers": rows}


def complete(root: Path, config: dict, path: str, content: str,
             line: int, character: int) -> dict:
    lang = _language(path)
    if not lang:
        return {"ok": True, "items": [], "error": "unsupported"}
    client = _client(Path(root), config, lang)
    if client is None:
        return {"ok": True, "items": [], "error": "lsp unavailable"}
    try:
        spec = _server(config, lang) or {}
        items = client.completion(Path(path), content, line, character,
                                  str(spec.get("language_id") or lang))
        return {"ok": True, "items": items, "language": lang}
    except Exception as exc:  # noqa: BLE001
        try:
            client.close()
        except Exception:
            pass
        _CACHE.pop((str(Path(root).resolve()), lang), None)
        return {"ok": True, "items": [], "error": str(exc)[:200]}


def definition(root: Path, config: dict, path: str, content: str,
               line: int, character: int) -> dict:
    lang = _language(path)
    if not lang:
        return {"ok": True, "items": [], "error": "unsupported"}
    client = _client(Path(root), config, lang)
    if client is None:
        return {"ok": True, "items": [], "error": "lsp unavailable"}
    try:
        spec = _server(config, lang) or {}
        items = client.definition(Path(path), content, line, character,
                                  str(spec.get("language_id") or lang))
        return {"ok": True, "items": items, "language": lang}
    except Exception as exc:  # noqa: BLE001
        try: client.close()
        except Exception: pass
        _CACHE.pop((str(Path(root).resolve()), lang), None)
        return {"ok": True, "items": [], "error": str(exc)[:200]}


def hover(root: Path, config: dict, path: str, content: str,
          line: int, character: int) -> dict:
    lang = _language(path)
    if not lang:
        return {"ok": True, "text": "", "error": "unsupported"}
    client = _client(Path(root), config, lang)
    if client is None:
        return {"ok": True, "text": "", "error": "lsp unavailable"}
    try:
        spec = _server(config, lang) or {}
        text = client.hover(Path(path), content, line, character,
                            str(spec.get("language_id") or lang))
        return {"ok": True, "text": text, "language": lang}
    except Exception as exc:  # noqa: BLE001
        try: client.close()
        except Exception: pass
        _CACHE.pop((str(Path(root).resolve()), lang), None)
        return {"ok": True, "text": "", "error": str(exc)[:200]}


def diagnostics(root: Path, config: dict, path: str, content: str) -> dict:
    lang = _language(path)
    if not lang:
        return {"ok": True, "items": [], "error": "unsupported"}
    client = _client(Path(root), config, lang)
    if client is None:
        return {"ok": True, "items": [], "error": "lsp unavailable"}
    try:
        spec = _server(config, lang) or {}
        items = client.diagnostics(Path(path), content,
                                   str(spec.get("language_id") or lang))
        return {"ok": True, "items": items, "language": lang}
    except Exception as exc:  # noqa: BLE001
        try: client.close()
        except Exception: pass
        _CACHE.pop((str(Path(root).resolve()), lang), None)
        return {"ok": True, "items": [], "error": str(exc)[:200]}

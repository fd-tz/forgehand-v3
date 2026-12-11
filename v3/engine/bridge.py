"""Forgehand v3 engine bridge.

传输：Windows 命名管道（C# 建服务端），无管道时回退 stdin/stdout。
启动策略：宿主带 FORGEHAND_WARM_UI=1 时，引擎进程一启动就在后台预热
UIServer，把 webui 导入与 WebView2 初始化并行，而不是等 ping 完再导入。
"""
from __future__ import annotations

import io
import json
import os
import sys
import threading
from pathlib import Path

PROTOCOL = 1
_server = None
_warm_started = False
_warm_ready = threading.Event()
_warm_error = ""


def _build_server(root: Path, project: Path):
    from src.core import config
    from src.harness import webui

    cfg = config.load_config(root / "config.json")
    server = webui.UIServer(root, cfg, project=project, port=8787)
    server.start()
    return server


def _warm() -> None:
    global _server, _warm_error
    try:
        root = Path(os.environ.get("FORGEHAND_ROOT") or os.getcwd()).resolve()
        project = Path(os.environ.get("FORGEHAND_PROJECT") or root).resolve()
        _server = _build_server(root, project)
    except Exception as exc:  # noqa: BLE001
        _warm_error = f"{type(exc).__name__}: {exc}"[:500]
    finally:
        _warm_ready.set()


def _maybe_warm() -> None:
    global _warm_started
    if os.environ.get("FORGEHAND_WARM_UI") == "1":
        _warm_started = True
        threading.Thread(target=_warm, name="ui-warmup", daemon=True).start()


def handle(method: str, params: dict) -> dict:
    global _server
    if method == "ping":
        return {"pong": True, "pid": os.getpid()}
    if method == "version":
        return {"engine": "v3-bridge", "protocol": PROTOCOL}
    if method == "state":
        return {"tasks": [], "ready": False, "note": "bridge skeleton"}
    if method == "ui.start":
        if _warm_started:
            _warm_ready.wait(15)
            if _server is None:
                raise RuntimeError("UI 预热失败：" + (_warm_error or "unknown"))
        else:
            root = Path(params.get("root") or os.getcwd()).resolve()
            project = Path(params.get("project") or root).resolve()
            _server = _build_server(root, project)
        return {"url": _server.url, "token": _server.auth_token,
                "auth_required": bool(_server.auth_required), "pid": os.getpid()}
    if method == "ui.stop" and _server is not None:
        _server.stop()
        return {"stopped": True}
    if method == "shutdown":
        return {"bye": True}
    raise ValueError(f"unknown method: {method}")


def _streams():
    """C# 宿主优先用命名管道；没有管道时退回 stdin/stdout，便于单测。"""
    name = os.environ.get("FORGEHAND_PIPE", "").strip()
    if not name:
        return sys.stdin, sys.stdout
    raw = open(r"\\.\pipe" + "\\" + name, "r+b", buffering=0)
    rw = io.TextIOWrapper(raw, encoding="utf-8", newline="\n", write_through=True)
    return rw, rw


def main() -> int:
    _maybe_warm()
    source, sink = _streams()
    for raw in source:
        line = raw.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
            result = handle(str(msg.get("method", "")), msg.get("params") or {})
            reply = {"id": msg.get("id"), "ok": True, "result": result}
        except Exception as exc:  # noqa: BLE001
            reply = {"id": None, "ok": False,
                     "error": {"code": "bad_request",
                               "message": f"{type(exc).__name__}: {exc}"[:300]}}
        sink.write(json.dumps(reply, ensure_ascii=False) + "\n")
        sink.flush()
        if reply.get("ok") and reply.get("result", {}).get("bye"):
            if _server is not None:
                _server.stop()
            break
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

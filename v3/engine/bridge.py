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
import time
from pathlib import Path

PROTOCOL = 1
ALLOWED_METHODS = {"ping", "version", "state", "ui.start", "project.open", "ui.stop", "shutdown"}
_server = None
_warm_started = False
_warm_ready = threading.Event()
_warm_error = ""
_sink = None
_sink_lock = threading.Lock()
_event_thread = None
_event_stop = threading.Event()


def _emit(event: str, data: dict) -> None:
    global _sink
    sink = _sink
    if sink is None:
        return
    line = json.dumps({"event": event, "data": data}, ensure_ascii=False)
    try:
        with _sink_lock:
            sink.write(line + "\n")
            sink.flush()
    except (OSError, ValueError):
        _event_stop.set()


def _start_event_pump(server) -> None:
    global _event_thread
    if _event_thread is not None:
        return
    _event_stop.clear()

    def pump() -> None:
        after = 0.0
        last_snapshot = ""
        while not _event_stop.is_set():
            try:
                rows = server.logs(after)
                for row in rows:
                    after = max(after, float(row.get("ts", 0) or 0))
                    _emit("log", row)
                snapshot = server.events("", 0)
                packed = json.dumps(snapshot, ensure_ascii=False, sort_keys=True)
                if packed != last_snapshot:
                    last_snapshot = packed
                    _emit("events", snapshot)
            except Exception:  # noqa: BLE001 —— 日志/事件读取失败不能打断任务
                pass
            time.sleep(0.4)

    _event_thread = threading.Thread(target=pump, name="event-pump", daemon=True)
    _event_thread.start()


def _build_server(root: Path, project: Path):
    from src.core import config
    from src.harness import webui

    cfg = config.load_config(root / "config.json")
    token = os.environ.get("FORGEHAND_UI_TOKEN", "").strip()
    server = webui.UIServer(root, cfg, project=project, port=8787, auth_token=token)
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
    if method not in ALLOWED_METHODS:
        raise ValueError("unknown method")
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
            if not params.get("root") or not params.get("project"):
                raise ValueError("ui.start requires root and project")
            root = Path(params["root"]).resolve()
            project = Path(params["project"]).resolve()
            _server = _build_server(root, project)
        _start_event_pump(_server)
        _emit("ui.ready", {"url": _server.url})
        return {"url": _server.url,
                "auth_required": bool(_server.auth_required), "pid": os.getpid()}
    if method == "project.open":
        if _server is None:
            raise RuntimeError("工作台尚未启动")
        target = _server.set_project(str(params.get("path") or ""))
        _emit("project.opened", {"project": str(target)})
        return {"project": str(target)}
    if method == "ui.stop" and _server is not None:
        _event_stop.set()
        _server.stop()
        return {"stopped": True}
    if method == "shutdown":
        return {"bye": True}
    raise ValueError("unknown method")


def _streams():
    """C# 宿主优先用命名管道；没有管道时退回 stdin/stdout，便于单测。"""
    name = os.environ.get("FORGEHAND_PIPE", "").strip()
    if not name:
        return sys.stdin, sys.stdout
    raw = open(r"\\.\pipe" + "\\" + name, "r+b", buffering=0)
    rw = io.TextIOWrapper(raw, encoding="utf-8", newline="\n", write_through=True)
    return rw, rw


MAX_LINE = 512 * 1024


def _drain_line(source) -> None:
    """丢掉超长行的剩余部分，避免下一行被截断成半条请求。"""
    while True:
        chunk = source.readline(65536)
        if not chunk or chunk.endswith("\n"):
            return


def main() -> int:
    _maybe_warm()
    global _sink
    source, _sink = _streams()
    sink = _sink
    while True:
        raw = source.readline(MAX_LINE + 1)
        if not raw:
            break
        if len(raw) > MAX_LINE:
            if not raw.endswith("\n"):
                _drain_line(source)
            reply = {"id": None, "ok": False,
                     "error": {"code": "line_too_long", "message": "line too long"}}
            sink.write(json.dumps(reply, ensure_ascii=False) + "\n")
            sink.flush()
            continue
        line = raw.strip()
        if not line:
            continue
        msg = None
        try:
            msg = json.loads(line)
            result = handle(str(msg.get("method", "")), msg.get("params") or {})
            reply = {"id": msg.get("id"), "ok": True, "result": result}
        except Exception:  # noqa: BLE001 —— 错误码足够，不把方法名/路径回显给客户端
            reply = {"id": msg.get("id") if isinstance(msg, dict) else None,
                     "ok": False, "error": {"code": "bad_request", "message": "bad request"}}
        sink.write(json.dumps(reply, ensure_ascii=False) + "\n")
        sink.flush()
        if reply.get("ok") and reply.get("result", {}).get("bye"):
            _event_stop.set()
            if _server is not None:
                _server.stop()
            break
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

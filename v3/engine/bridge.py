"""Forgehand v3 engine bridge (skeleton).

只处理 ping/version/shutdown；不导入 RalphLoop，保证宿主首屏不被 Python
重模块阻塞。后续把现有 UIServer / 任务 API 接到同名方法上。
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

PROTOCOL = 1
_server = None


def handle(method: str, params: dict) -> dict:
    if method == "ping":
        return {"pong": True, "pid": os.getpid()}
    if method == "version":
        return {"engine": "v3-bridge", "protocol": PROTOCOL}
    if method == "state":
        return {"tasks": [], "ready": False, "note": "bridge skeleton"}
    if method == "ui.start":
        global _server
        from src.core import config
        from src.harness import webui
        root = Path(params.get("root") or os.getcwd()).resolve()
        project = Path(params.get("project") or root).resolve()
        cfg = config.load_config(root / "config.json")
        _server = webui.UIServer(root, cfg, project=project, port=8787)
        url = _server.start()
        return {"url": url, "token": _server.auth_token,
                "auth_required": bool(_server.auth_required), "pid": os.getpid()}
    if method == "ui.stop" and _server is not None:
        _server.stop()
        return {"stopped": True}
    if method == "shutdown":
        return {"bye": True}
    raise ValueError(f"unknown method: {method}")


def main() -> int:
    for raw in sys.stdin:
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
        sys.stdout.write(json.dumps(reply, ensure_ascii=False) + "\n")
        sys.stdout.flush()
        if reply.get("ok") and reply.get("result", {}).get("bye"):
            if _server is not None:
                _server.stop()
            break
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

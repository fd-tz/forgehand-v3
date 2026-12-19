"""Forgehand v3 启动自测：启动宿主，等它自动关闭，打印 startup.log。"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

root = Path(__file__).resolve().parents[1]
exe = root / "v3" / "Forgehand.Host" / "bin" / "Release" / "net8.0-windows" / "Forgehand.Host.exe"
if not exe.is_file():
    print(f"找不到 {exe}，先运行 v3/build_v3.ps1", file=sys.stderr)
    raise SystemExit(2)

env = dict(os.environ,
           FORGEHAND_PYTHON=sys.executable,
           FORGEHAND_ROOT=str(root),
           FORGEHAND_PROJECT=str(root),
           FORGEHAND_SELFTEST="1",
           FORGEHAND_ALLOW_MULTI="1")
log = root / "v3" / "startup.log"
log.unlink(missing_ok=True)
proc = subprocess.Popen([str(exe)], cwd=str(root), env=env)
try:
    proc.wait(timeout=30)
except subprocess.TimeoutExpired:
    proc.kill()
    print("v3 自测 30 秒未结束", file=sys.stderr)
    raise SystemExit(1)
print(log.read_text(encoding="utf-8") if log.is_file() else "startup.log 缺失")
raise SystemExit(proc.returncode)

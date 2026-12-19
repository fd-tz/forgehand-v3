"""End-to-end installer check: clean env -> silent install -> host selftest.

Run: python v3/e2e_verify.py --setup <Setup.exe>
Verifies the embedded Python is used (no system python on PATH), the C# host
connects over the pipe, the C++ native job is assigned, and the UI becomes ready.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--setup", default=str(Path(__file__).resolve().parent / "dist" /
                        "snapshot-2026-12-19" / "Forgehand-v3-snapshot-20261219-Setup.exe"))
    parser.add_argument("--keep", action="store_true")
    args = parser.parse_args()
    setup = Path(args.setup).resolve()
    if not setup.is_file():
        raise SystemExit(f"Setup not found: {setup}")
    base = Path(tempfile.mkdtemp(prefix="forgehand-e2e-"))
    install, home = base / "install", base / "home"
    appdata, local, temp = base / "appdata", base / "appdata" / "Local", base / "temp"
    for path in (install, home, local, temp):
        path.mkdir(parents=True, exist_ok=True)
    copy = base / "setup.exe"
    shutil.copy2(setup, copy)
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith("FORGEHAND")
           and k.upper() not in ("PYTHONHOME", "PYTHONPATH", "PYTHONSTARTUP", "VIRTUAL_ENV")}
    env.update({"USERPROFILE": str(home), "HOME": str(home), "HOMEDRIVE": "C:",
                "HOMEPATH": str(home), "APPDATA": str(appdata),
                "LOCALAPPDATA": str(local), "TEMP": str(temp), "TMP": str(temp),
                "PATH": r"C:\Windows\System32;C:\Windows;C:\Windows\System32\Wbem",
                "PYTHONNOUSERSITE": "1"})
    result = subprocess.run([str(copy), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART",
                             f"/DIR={install}"], env=env, timeout=180)
    probe = subprocess.run(["cmd", "/c", "where python"], env=env,
                           capture_output=True, text=True)
    host_env = dict(env, FORGEHAND_ROOT=str(install), FORGEHAND_PROJECT=str(install),
                    FORGEHAND_SELFTEST="1", FORGEHAND_ALLOW_MULTI="1")
    host = subprocess.Popen([str(install / "Forgehand.Host.exe")],
                            cwd=str(install), env=host_env)
    try:
        host.wait(timeout=40)
    except subprocess.TimeoutExpired:
        host.kill()
        host.wait()
    log_path = install / "v3" / "startup.log"
    log = log_path.read_text(encoding="utf-8", errors="replace") if log_path.is_file() else ""
    report = {
        "setup": str(setup),
        "setup_sha256": hashlib.sha256(setup.read_bytes()).hexdigest(),
        "base": str(base),
        "install_exit": result.returncode,
        "host_exit": host.returncode,
        "system_python_on_path": probe.returncode == 0,
        "embedded_python": (install / "python" / "python.exe").is_file(),
        "engine_ready": "engine-ready" in log,
        "ui_ready": "ui-ready" in log,
        "native_job": "native-job assigned" in log,
        "native_files": "native-files" in log,
        "startup_log_tail": log[-800:],
    }
    # Inno Setup writes an uninstall registry entry; remove it before deleting the
    # temp directory, otherwise the next install sees a ghost installation and exits 1.
    uninstaller = install / "unins000.exe"
    if uninstaller.is_file():
        try:
            subprocess.run([str(uninstaller), "/VERYSILENT", "/SUPPRESSMSGBOXES",
                            "/NORESTART"], timeout=120)
        except Exception:
            pass
    report["ok"] = (result.returncode == 0 and host.returncode == 0
                    and not report["system_python_on_path"] and report["embedded_python"]
                    and report["engine_ready"] and report["ui_ready"]
                    and report["native_job"] and report["native_files"])
    (base / "e2e_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2),
                                         encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not args.keep:
        shutil.rmtree(base, ignore_errors=True)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

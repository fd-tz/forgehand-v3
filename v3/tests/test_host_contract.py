"""Static contracts for C# host, C++ native layer and Inno installer.

The real build/selftest runs in CI; these guard security-critical wiring so a
refactor cannot silently drop pipe ACL, client PID checks or installer version.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_pipe_acl_pid_and_event_bridge_contract():
    engine = _read("v3/Forgehand.Host/EngineClient.cs")
    assert "NamedPipeServerStreamAcl.Create" in engine
    assert "GetNamedPipeClientProcessId" in engine
    assert "CreateRestrictedPipe" in engine
    assert "FORGEHAND_UI_TOKEN" in engine
    assert "IsEngineClient" in engine
    assert "ui.start" in engine
    main = _read("v3/Forgehand.Host/MainForm.cs")
    assert "PostWebMessageAsJson" in main
    assert 'name == "events"' in main
    bridge = _read("v3/engine/bridge.py")
    assert 'token' not in bridge.split("def handle", 1)[1].split("def _streams", 1)[0]


def test_native_job_and_installer_contract():
    native = _read("v3/Forgehand.Native/src/job.cpp")
    for symbol in ("CreateJobObjectW", "AssignProcessToJobObject",
                   "SetInformationJobObject", "TerminateJobObject"):
        assert symbol in native
    installer = _read("v3/installer/Forgehand_v3.iss")
    assert "MyAppVersion" in installer
    assert 'Source: "..\\dist\\win-x64\\*"' in installer
    csproj = _read("v3/Forgehand.Host/Forgehand.Host.csproj")
    assert "System.IO.Pipes.AccessControl" in csproj
    assert "3.0.0-dev." in csproj

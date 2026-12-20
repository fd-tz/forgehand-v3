"""v2.5 modules: updater cache, offline license rejection, autopilot morning report."""
from __future__ import annotations

import json
import time
from pathlib import Path
from types import SimpleNamespace

import pytest


def test_updater_version_comparison_and_cache(tmp_path: Path):
    from src.harness import updater

    assert updater._version("v2.5.0-dev.3") == (2, 5, 0, 3)
    assert updater.CURRENT.startswith("3.")
    assert updater._version("v3.0.0-dev.8") > updater._version("v3.0.0-dev.7")
    cache = tmp_path / ".harness" / "update_cache.json"
    cache.parent.mkdir(parents=True)
    cache.write_text(json.dumps({"ok": True, "current": updater.CURRENT,
                                 "latest": "9.9.9", "has_update": True,
                                 "fetched_at": time.time()}), encoding="utf-8")
    result = updater.check(tmp_path, {}, force=False)
    assert result["cached"] is True and result["latest"] == "9.9.9"


def test_license_rejects_bad_token():
    from src.harness.license import LicenseError, verify

    with pytest.raises(LicenseError):
        verify("not-a-license")
    with pytest.raises(LicenseError):
        verify("abc.def")


def test_autopilot_empty_queue_writes_morning_report(tmp_path: Path):
    from src.harness import autopilot

    class Tasks:
        def next_pending(self):
            return None

    loop = SimpleNamespace(tasks=Tasks(), guard=SimpleNamespace(
        session_tokens=0, cost_yuan=0.0, max_session_tokens=0))
    server = SimpleNamespace(root=tmp_path, control=SimpleNamespace(
        read=lambda: SimpleNamespace(stopped=False)))
    report = autopilot.run(server, loop, hours=0, max_tasks=1)
    assert report["reason"] == "queue_empty"
    assert Path(report["report"]).is_file()
    saved = json.loads(Path(report["report"]).read_text(encoding="utf-8"))
    assert saved["reason"] == "queue_empty"

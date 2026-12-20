"""轻量更新检查：GitHub releases/latest + 24h 缓存 + ETag。

只提示，不自动下载，不阻塞启动；网络失败静默返回缓存或空结果。
"""
from __future__ import annotations

import json
import re
import time
import urllib.request
from pathlib import Path

try:
    from .. import __version__ as CURRENT
except Exception:  # pragma: no cover
    CURRENT = "3.0.0.dev8"
# v3 测试仓库只有 prerelease；/releases/latest 会 404，必须拉列表本地挑最新。
API = "https://api.github.com/repos/fd-tz/forgehand-v3/releases?per_page=30"
TTL = 24 * 3600


def _version(text: str) -> tuple[int, ...]:
    nums = re.findall(r"\d+", str(text or ""))
    return tuple(int(x) for x in nums[:4]) or (0,)


def _cache(root: Path) -> Path:
    return Path(root) / ".harness" / "update_cache.json"


def check(root: Path, config: dict, force: bool = False) -> dict:
    cache = _cache(root)
    cached = {}
    if cache.is_file():
        try:
            cached = json.loads(cache.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            cached = {}
    if not force and cached and time.time() - float(cached.get("fetched_at", 0)) < TTL:
        return {**cached, "cached": True}
    url = str(((config.get("update") or {}).get("api_url")) or API)
    headers = {"User-Agent": "Forgehand-updater/1", "Accept": "application/vnd.github+json"}
    if cached.get("etag"):
        headers["If-None-Match"] = str(cached["etag"])
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=8) as response:
            raw = response.read(512 * 1024)
            etag = response.headers.get("ETag", "")
    except Exception as exc:  # noqa: BLE001
        if cached:
            return {**cached, "cached": True, "error": type(exc).__name__}
        return {"ok": False, "current": CURRENT, "latest": "", "has_update": False,
                "error": type(exc).__name__, "cached": False}
    try:
        release = json.loads(raw.decode("utf-8"))
        if isinstance(release, list):
            rows = [x for x in release if isinstance(x, dict)
                    and not x.get("draft") and x.get("tag_name")]
            if not rows:
                raise ValueError("no release")
            release = max(rows, key=lambda x: _version(x.get("tag_name", "")))
        latest = str(release.get("tag_name") or "").lstrip("vV")
        data = {
            "ok": True,
            "current": CURRENT,
            "latest": latest,
            "has_update": bool(latest) and _version(latest) > _version(CURRENT),
            "url": str(release.get("html_url") or ""),
            "notes": str(release.get("body") or "")[:4000],
            "etag": etag,
            "fetched_at": time.time(),
        }
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return {**data, "cached": False}
    except (ValueError, TypeError) as exc:
        return {"ok": False, "current": CURRENT, "latest": "", "has_update": False,
                "error": type(exc).__name__, "cached": False}

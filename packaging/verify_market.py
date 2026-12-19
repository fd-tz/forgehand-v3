"""CI 守卫：市场索引 + 所有官方包必须验签通过，防止“签名对不上/市场空白”。"""
from __future__ import annotations

import base64
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.harness import plugin_market, plugin_signature  # noqa: E402


def main() -> int:
    index = plugin_market.load(ROOT, {}, force=False)
    if index.get("error"):
        print("market load failed:", index["error"])
        return 1
    count = len(index.get("plugins", []))
    if count < 7:
        print("market entries:", count)
        return 1
    raw = (ROOT / "plugins_market.json").read_bytes()
    sig = base64.b64decode((ROOT / "plugins_market.sig").read_text(encoding="ascii").strip())
    plugin_signature.verify_data(raw, sig)
    for item in index["plugins"]:
        name = str(item.get("download", "")).rsplit("/", 1)[-1]
        package = ROOT / "plugins_market" / "packages" / name
        if not package.is_file():
            print("missing package:", name)
            return 1
        tmp = Path(tempfile.mkdtemp(prefix="fh-market-"))
        try:
            with zipfile.ZipFile(package) as z:
                z.extractall(tmp)
            plugin_signature.verify(tmp)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        print("ok", item["id"], name)
    print("market verified:", count)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

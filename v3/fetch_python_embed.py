"""下载并配置 Windows embeddable Python，供 v3 安装包自带运行时。"""
from __future__ import annotations

import argparse
import io
import sys
import urllib.request
import zipfile
from pathlib import Path

VERSION = "3.14.0"
URL = f"https://www.python.org/ftp/python/{VERSION}/python-{VERSION}-embed-amd64.zip"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", required=True)
    args = parser.parse_args()
    target = Path(args.target)
    target.mkdir(parents=True, exist_ok=True)
    print(f"下载 Python {VERSION} embeddable…")
    with urllib.request.urlopen(URL, timeout=120) as response:
        data = response.read()
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        archive.extractall(target)
    pth = next(target.glob("python*._pth"))
    lines = pth.read_text(encoding="utf-8").splitlines()
    for entry in ("..", "..\\src"):
        if entry not in lines:
            lines.append(entry)
    pth.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"已写入 {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

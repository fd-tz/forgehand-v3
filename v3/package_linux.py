"""打 Linux 验证包：源码 + v3 Linux 宿主 + 测试 + 验证说明。"""
from __future__ import annotations

import hashlib
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "v3" / "dist" / "Forgehand_v3_Linux_验证包_20261212.zip"
PREFIX = "forgehand-v3-linux/"
SKIP_NAMES = {".git", ".harness", ".agent_logs", ".pytest_cache", ".ruff_cache",
              "__pycache__", "build", "dist", "bin", "obj", "node_modules",
              "config.json", ".env"}
SKIP_SUFFIX = {".pyc", ".pyo"}

HTML = """# Forgehand v3 · Linux 沙盒验证说明

这个包是源码验证包，不是 Linux 二进制安装包。

## 1. 安装 Python

需要 Python 3.10+（推荐 3.12/3.13/3.14）。

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -U pip
python -m pip install -e .
```

如果只跑测试，也可以不建 venv，但要确保 `pytest` 可安装：

```bash
python3 -m pip install pytest
```

## 2. 跑测试

```bash
python3 -m pytest tests -q
python3 -m pytest v3/tests -q
```

说明：
- 压缩包内含中文路径，优先用 `python3 -m zipfile -e` 解压；用系统 `unzip` 出现乱码会导致 `docs/素材清单.md` 找不到，不是代码失败。
- `tests/` 里有 Windows 专有部分（DPAPI、Job Object、PowerShell 选择框），Linux 上应被跳过或单独失败，不要把它当成 Linux 功能回归。
- `v3/tests/` 是引擎协议测试，必须全过。

## 3. 验证 v3 引擎桥

```bash
printf '%s\n' '{"id":1,"method":"ping","params":{}}' '{"id":2,"method":"shutdown","params":{}}' | python3 -u -m v3.engine.bridge
```

预期输出两行 JSON：`pong` 和 `bye`。

## 4. 验证 Linux 宿主（可选，需要 .NET 8 SDK）

```bash
dotnet build v3/Forgehand.Host.Linux/Forgehand.Host.Linux.csproj -c Release
FORGEHAND_ROOT="$(pwd)" dotnet run --project v3/Forgehand.Host.Linux -- --selftest
```

`--selftest` 不打开浏览器，只启动 Python 引擎和 UIServer，成功后退出。
没有 .NET SDK 时，第 2、3 步已足够验证 Python/协议层。

## 5. 验证源版工作台（无桌面环境时不要执行）

```bash
./start.sh
```

它会启动本地 UIServer 并尝试打开浏览器。无桌面/无 `xdg-open` 时只打印 URL，不代表失败。

## 需要反馈的结果

请把以下输出发回：
- `pytest tests -q` 的通过/失败数量与失败栈
- `pytest v3/tests -q` 的结果
- 第 3 步两行 JSON
- Linux 发行版、Python 版本、是否安装 .NET 8
"""


def keep(path: Path) -> bool:
    rel = path.relative_to(ROOT)
    if any(part in SKIP_NAMES for part in rel.parts):
        # 测试/运行依赖 dist/plugins 签名样例与 .harness/prompts 模板；
        # 只放行这两小块，运行状态/配置仍然排除。
        allow = rel.parts[:2] in (("dist", "plugins"), (".harness", "prompts"))
        if not allow:
            return False
    if path.suffix in SKIP_SUFFIX:
        return False
    return True


def main() -> int:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    files = [p for p in ROOT.rglob("*") if p.is_file() and keep(p)]
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for path in files:
            arc = PREFIX + path.relative_to(ROOT).as_posix()
            mode = 0o100755 if path.suffix == ".sh" else 0o100644
            info = zipfile.ZipInfo(arc, date_time=time.localtime(path.stat().st_mtime)[:6])
            info.external_attr = mode << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, path.read_bytes())
        info = zipfile.ZipInfo(PREFIX + "LINUX_验证说明.md")
        info.external_attr = 0o100644 << 16
        info.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(info, HTML)
    digest = hashlib.sha256(OUT.read_bytes()).hexdigest()
    print(f"zip={OUT}")
    print(f"files={len(files)+1} size={OUT.stat().st_size} sha256={digest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

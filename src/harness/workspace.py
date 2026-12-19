"""初始项目根：程序目录 ≠ 用户项目目录。

便携版/安装版第一次打开时，若没有显式 --project，不能把 exe 所在目录
当项目树展示（用户会看到 Forgehand.exe、config.json、.harness 等内部文件）。
"""
from __future__ import annotations

import os
from pathlib import Path

DEFAULT_NAME = "锻匠工作区"


def initial_project(root: Path) -> Path | None:
    """返回安全的初始项目目录；非便携/安装形态返回 None，沿用旧逻辑。"""
    root = Path(root)
    env = os.environ.get("FORGEHAND_WORKSPACE_DIR", "").strip()
    base = Path(env) if env else Path.home() / "Desktop" / DEFAULT_NAME
    base = base.resolve()
    base.mkdir(parents=True, exist_ok=True)
    return base


def project_allowed(target: Path, config: dict | None = None) -> bool:
    """只允许用户主目录、临时目录或显式配置的根；阻止 /etc 等系统目录。"""
    import tempfile
    from pathlib import Path
    resolved = Path(target).expanduser().resolve()
    roots = [Path.home().resolve(), Path(tempfile.gettempdir()).resolve()]
    cfg = (config or {}).get("security") or {}
    for raw in cfg.get("allowed_project_roots") or []:
        try:
            roots.append(Path(str(raw)).expanduser().resolve())
        except OSError:
            continue
    return any(resolved == root or root in resolved.parents for root in roots)

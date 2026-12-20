"""程序内运行：跑当前文件 / 跑项目测试，把结果直接回给工作台。

为什么放在 harness 而不是 core/tools：
- 这是**人点按钮**发起的本地执行，不是 Agent 的工具调用，不占 12 组、
  不进模型上下文；和 `run_tests` 工具（验收命令）是两条路。
- 只允许项目内文件、固定超时、输出截断，避免一次误点把界面卡死。
"""
from __future__ import annotations

import shlex
import sys
import time
from pathlib import Path

from ..core import sandbox

MAX_OUTPUT = 20_000
RUN_TIMEOUT = 30
TEST_TIMEOUT = 180
# 人工点按钮发起的项目命令白名单；无 shell、argv 数组、二次确认。
ALLOWED_COMMANDS = {
    "python", "python3", "py", "pip", "pip3", "pytest", "ruff",
    "npm", "npx", "node", "pnpm", "yarn", "cargo", "rustc", "go",
    "dotnet", "cmake", "make", "ninja", "gradle", "mvn", "javac", "java",
}


def _python(project: Path | None = None) -> str:
    from ..core import runtime

    exe = runtime.python_executable(project)
    if exe:
        return exe
    if not getattr(sys, "frozen", False):
        return sys.executable
    raise ValueError("找不到本机 Python：请在 config.runtime.python 指定")


def _run(args: list[str], cwd: Path, timeout: int) -> dict:
    """通过 sandbox 执行：清洗环境变量并套 CPU/内存/进程上限。

    FH-01/FH-04 的 PoC 依赖“/api/exec 直接 subprocess、继承完整环境”；
    这里复用 Agent 验收同一条沙箱路径，编辑器运行不再比验收更宽松。
    """
    started = time.time()
    try:
        result = sandbox.run_command(
            args, Path(cwd), timeout=timeout,
            max_output_chars=MAX_OUTPUT,
        )
        code, out, err = result.returncode, result.stdout, result.stderr
    except sandbox.SandboxError as exc:
        return {"ok": False, "code": -1, "stdout": "",
                "stderr": f"启动失败: {exc}", "seconds": 0.0}
    return {"ok": code == 0, "code": code,
            "stdout": (out or "")[-MAX_OUTPUT:],
            "stderr": (err or "")[-MAX_OUTPUT:],
            "seconds": round(time.time() - started, 2)}


def run_file(project: Path, rel: str, timeout: int = RUN_TIMEOUT) -> dict:
    """运行项目内的一个 Python 文件（在项目根下，30s 超时）。"""
    target = (Path(project) / rel).resolve()
    root = Path(project).resolve()
    if root not in target.parents and target != root:
        raise ValueError("只能运行项目内的文件")
    if not target.is_file():
        raise ValueError(f"文件不存在: {rel}")
    if target.suffix.lower() != ".py":
        raise ValueError("目前只支持直接运行 .py 文件（其它类型请用跑测试）")
    result = _run([_python(root), str(target)], root, timeout)
    result["command"] = f"python {target.relative_to(root).as_posix()}"
    return result


def run_tests(project: Path, timeout: int = TEST_TIMEOUT) -> dict:
    """在项目根跑 `pytest -q`，输出截断到 20KB。"""
    result = _run([_python(Path(project)), "-m", "pytest", "-q", "--disable-warnings"],
                  Path(project), timeout)
    result["command"] = "python -m pytest -q --disable-warnings"
    return result


def run_command(project: Path, command: str, timeout: int = TEST_TIMEOUT,
                allowed: set[str] | None = None) -> dict:
    """运行人工确认过的项目命令；不经过 shell，不继承模型 Key。"""
    project = Path(project).resolve()
    try:
        argv = shlex.split(str(command or ""))
    except ValueError as exc:
        raise ValueError(f"命令解析失败: {exc}") from exc
    if not argv:
        raise ValueError("命令不能为空")
    name = Path(argv[0]).name.lower()
    allow = allowed or ALLOWED_COMMANDS
    if name not in allow:
        raise ValueError(f"命令不在白名单: {argv[0]}（可用: {', '.join(sorted(allow))}）")
    if name in ("python", "python3", "py"):
        if any(x in ("-c", "-") for x in argv[1:]):
            raise ValueError("python -c 不允许；请写脚本或使用 python -m")
        argv[0] = _python(project)
    result = _run(argv, project, timeout)
    result["command"] = " ".join(argv)
    return result


def run_route(project: Path, rel: str, mode: str = "file",
              command: str = "") -> dict:
    if str(mode) == "tests":
        return run_tests(Path(project))
    if str(mode) == "command":
        return run_command(Path(project), command)
    return run_file(Path(project), rel)

"""图形化运行时：生成代码 → 项目内受限子进程 → 指令回放 / 停止 / 重置。

安全口径与编辑器"运行"按钮一致（runner.run_file 那条路）：
- 复用 core.sandbox.spawn_command：argv 归一化、凭据清洗、平台闸门、
  rlimit（Unix）/ Job Object（Windows）、setsid 进程组隔离；
- 脚本只写到 <项目>/graphical/ 下的固定文件名，工作目录是项目根；
- 固定超时 + 输出截断；停止按钮从另一个 HTTP 线程杀整个进程组；
- 前端传来的只是工作区 JSON，代码一律由后端生成，页面传来的 code 不执行。
"""
from __future__ import annotations

import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

from ..core import sandbox, winjob
from . import graphical

RUN_TIMEOUT = 8
MAX_OUTPUT = 20_000


class GraphicalRuntime:
    """单例：一个工作台同时只跑一个图形化预览。"""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.proc: subprocess.Popen | None = None
        self.status = "idle"
        self.last_instructions: list[dict[str, Any]] = []
        self.last_stdout = ""
        self.last_stderr = ""

    def _kill(self, proc: subprocess.Popen) -> None:
        handle = getattr(proc, "_fh_job_handle", None)
        if handle is not None:
            # close_job 带 KILL_ON_JOB_CLOSE，等价于干掉整个 Job 里的进程树。
            winjob.close_job(handle)
            setattr(proc, "_fh_job_handle", None)
            return
        if proc.poll() is not None:
            return
        try:
            if os.name == "posix":
                os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
            else:
                proc.terminate()
        except (ProcessLookupError, PermissionError, OSError):
            proc.kill()

    def stop(self) -> dict[str, Any]:
        with self.lock:
            proc = self.proc
        if proc is not None:
            self._kill(proc)
        self.status = "stopped"
        return {"ok": True, "status": self.status,
                "instructions": self.last_instructions}

    def reset(self) -> dict[str, Any]:
        self.stop()
        with self.lock:
            self.last_instructions = []
            self.last_stdout = ""
            self.last_stderr = ""
            self.status = "idle"
        return {"ok": True, "status": "idle", "instructions": []}

    def state(self) -> dict[str, Any]:
        with self.lock:
            return {"status": self.status,
                    "running": self.proc is not None,
                    "instructions": self.last_instructions,
                    "stderr": self.last_stderr[-2000:]}

    def run(self, project: Path, workspace: Any) -> dict[str, Any]:
        """后端重新生成代码，写入项目内脚本并受限执行；结果即预览指令。"""
        from ..core import runtime as core_runtime

        code = graphical.generate_python(workspace)
        root = Path(project).resolve()
        graphical.ensure_runtime(root)
        script = graphical.project_path(root, "run", ".py")
        script.parent.mkdir(parents=True, exist_ok=True)
        script.write_text(code, encoding="utf-8")
        python = core_runtime.python_executable(root) or sys.executable

        with self.lock:
            if self.proc is not None:
                return {"ok": False, "error": "已有预览在运行，请先停止",
                        "instructions": self.last_instructions}
        try:
            proc = sandbox.spawn_command(
                [python, str(script)], root, cpu_seconds=RUN_TIMEOUT,
                memory_mb=256, max_processes=16)
        except sandbox.SandboxError as exc:
            return {"ok": False, "error": f"启动失败: {exc}", "instructions": []}
        with self.lock:
            self.proc = proc
            self.status = "running"
        started = time.time()
        timed_out = False
        try:
            stdout, stderr = proc.communicate(timeout=RUN_TIMEOUT)
        except subprocess.TimeoutExpired:
            timed_out = True
            self._kill(proc)
            stdout, stderr = proc.communicate()
        finally:
            self._kill(proc) if proc.poll() is None else None
            handle = getattr(proc, "_fh_job_handle", None)
            if handle is not None:
                winjob.close_job(handle)
                setattr(proc, "_fh_job_handle", None)
            with self.lock:
                self.proc = None
                self.status = "stopped" if timed_out else "finished"
        stdout = (stdout or "")[-MAX_OUTPUT:]
        stderr = (stderr or "")[-MAX_OUTPUT:]
        instructions = graphical.parse_instructions(stdout)
        with self.lock:
            self.last_instructions = instructions
            self.last_stdout = stdout
            self.last_stderr = stderr
        return {"ok": proc.returncode == 0 and not timed_out,
                "status": self.status,
                "code": code,
                "instructions": instructions,
                "stdout": stdout[-2000:], "stderr": stderr[-2000:],
                "timed_out": timed_out,
                "seconds": round(time.time() - started, 2)}


RUNTIME = GraphicalRuntime()

"""任务对话与完成说明：DSH 式「跑完补一段说明 + 可追问」。

说明由本地任务/产物生成，不额外调模型；追问才调模型。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from ..core import config as cfgmod
from ..core import llm
from . import artifacts, chat_store, dsh_skills

CHAT_TOOLS = [
    {"type": "function", "function": {
        "name": "read_file",
        "description": "读取当前项目里的文件；修改前先读，避免覆盖或凭空猜。",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "项目内相对路径"}},
            "required": ["path"]}}},
    {"type": "function", "function": {
        "name": "list_files",
        "description": "列出当前项目里的文件，找代码/生成的页面。",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "可选关键字"}}}}},
    {"type": "function", "function": {
        "name": "write_file",
        "description": "把完整文件直接写入当前项目。适合用户要求做一个独立小作品/页面/脚本；能落文件就不要只贴代码块。路径必须是项目内相对路径。",
        "parameters": {"type": "object", "properties": {
            "path": {"type": "string", "description": "项目内相对路径，如 snake.html"},
            "content": {"type": "string", "description": "完整文件内容"},
            "summary": {"type": "string", "description": "一句话说明"},
        }, "required": ["path", "content"]}}},
    {"type": "function", "function": {
        "name": "create_task",
        "description": "把需要多步修改现有项目、跑测试、验收的需求建成工作任务并启动。",
        "parameters": {"type": "object", "properties": {
            "title": {"type": "string", "description": "短标题"},
            "instruction": {"type": "string", "description": "完整任务指令与验收标准"},
        }, "required": ["title", "instruction"]}}},
]


def _task(server, task_id: str):
    return server.store.get(str(task_id or ""))


def _files(server, task) -> list[str]:
    info = artifacts.describe(server.root, server.config, task, server.store,
                              server.project)
    return [str(item.get("path", "")) for item in info.get("files", [])][:40]




def _generated_context(server, history) -> str:
    """把最近生成/修改过的文件内容带进通用对话上下文，支持“你再改改”。"""
    project = Path(getattr(server, "project", "") or ".")
    names = []
    for item in (history or [])[-10:]:
        if not isinstance(item, dict) or item.get("role") != "assistant":
            continue
        text = str(item.get("content") or "")
        for block in re.findall(r"已生成文件：([^\n]+)", text):
            names += [x.strip() for x in block.split("、") if x.strip()]
    out = []
    seen = set()
    used = 0
    for name in names[-5:]:
        if name in seen:
            continue
        seen.add(name)
        try:
            target = (project / name).resolve()
            if project.resolve() not in target.parents or not target.is_file():
                continue
            content = target.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        chunk = content[:12000]
        out.append(f"文件 {name}（{len(content)} 字符）：\n```\n{chunk}\n```")
        used += len(chunk)
        if used >= 30000:
            break
    return "\n\n".join(out)



def summary(server, task_id: str) -> dict:
    task = _task(server, task_id)
    files = _files(server, task)
    note = str(getattr(task, "note", "") or "").strip()
    lines = [f"## {task.title}", "", f"状态：**{task.status}**"]
    if note:
        lines += ["", note]
    if files:
        lines += ["", "产物："]
        lines += [f"- `{name}`" for name in files]
    if task.status == "done":
        lines += ["", "可以直接点「看作品」或「打开文件夹」验收。"]
    return {"task_id": task.id, "status": task.status,
            "markdown": "\n".join(lines), "files": files}


def reply(server, task_id: str, message: str,
          history: list | None = None, skills: list | None = None) -> dict:
    message = str(message or "").strip()
    if not message:
        raise ValueError("消息不能为空")
    task = _task(server, task_id) if str(task_id or "").strip() else None
    if task is not None:
        files = _files(server, task)
        context = (f"任务：{task.title}\n状态：{task.status}\n备注：{task.note or ''}\n"
                   f"文件：{', '.join(files[:20]) or '（无）'}")
        system_text = ("你是锻匠工作台里的助手。基于给定任务、状态和产物回答，"
                       "中文、简洁、直接；不要编造不存在的文件。")
    else:
        context = "这是通用对话，没有绑定具体任务。"
        system_text = ("你是锻匠工作台里的 AI 助手。中文、简洁、直接；"
                       "涉及代码时给可执行建议，不要编造不存在的文件。"
                       "用户让你修改/检查已有页面或代码时，先看下面附带的内容；"
                       "需要改就直接用 write_file 写回完整文件，不要只回复一句建议。")
        recent = _generated_context(server, history)
        if recent:
            system_text += "\n\n最近生成的文件内容（可直接修改）：\n" + recent
    key = cfgmod.get_api_key()
    model = server.config.get("model") or {}
    skill_text = dsh_skills.prompt(server.root, skills) if getattr(server, "root", None) else ""
    if skill_text:
        system_text += "\n\n" + skill_text
    messages = [{"role": "system", "content": system_text}]
    if task is not None:
        messages.append({"role": "system", "content": context})
    for item in (history or [])[-20:]:
        if not isinstance(item, dict):
            continue
        role = str(item.get("role") or "")
        content = str(item.get("content") or "")
        if role in ("user", "assistant") and content:
            messages.append({"role": role, "content": content[:6000]})
    messages.append({"role": "user", "content": message})
    result = llm.chat(
        messages=messages,
        api_key=key,
        model=model.get("model", ""),
        base_url=model.get("base_url", ""),
        timeout=int(model.get("timeout_seconds", 120)),
        max_tokens=8192,
        tool_choice="auto" if task is None else "none",
        tools=CHAT_TOOLS if task is None else None,
        thinking="disabled",
    )
    def _tool_call(res):
        return res.tool_calls[0] if getattr(res, "tool_calls", None) else None

    def _parse_tool(call):
        try:
            return call.get("name"), json.loads(call.get("arguments") or "{}")
        except (ValueError, TypeError) as exc:
            raise ValueError("工具参数不完整") from exc

    tool_call = _tool_call(result)
    if tool_call and task is None:
        # read/list 是可连续调用的只读工具：先执行，把结果作为 tool 消息回给模型。
        for _ in range(3):
            try:
                name0, args0 = _parse_tool(tool_call)
            except ValueError:
                break
            if name0 not in ("read_file", "list_files"):
                break
            try:
                if name0 == "read_file":
                    rel = str(args0.get("path") or "").strip()
                    target = server.safe_path(rel)
                    result_text = Path(target).read_text(encoding="utf-8", errors="replace")[:20000]
                else:
                    query = str(args0.get("query") or "").lower()
                    files = []
                    for f in Path(server.project).rglob("*"):
                        if f.is_file() and ".harness" not in f.parts:
                            rel = f.relative_to(server.project).as_posix()
                            if not query or query in rel.lower():
                                files.append(rel)
                        if len(files) >= 200:
                            break
                    result_text = "\n".join(files) or "（没有文件）"
            except Exception as exc:  # noqa: BLE001
                result_text = f"工具失败：{exc}"
            messages.append({"role": "assistant", "content": "",
                             "tool_calls": [{"id": tool_call.get("id", ""), "type": "function",
                                             "function": {"name": name0,
                                                          "arguments": tool_call.get("arguments", "")}}]})
            messages.append({"role": "tool", "tool_call_id": tool_call.get("id", ""),
                             "name": name0, "content": result_text[:20000]})
            result = llm.chat(
                messages=messages, api_key=key, model=model.get("model", ""),
                base_url=model.get("base_url", ""),
                timeout=int(model.get("timeout_seconds", 120)), max_tokens=8192,
                tool_choice="auto", tools=CHAT_TOOLS, thinking="disabled",
            )
            tool_call = _tool_call(result)
            if tool_call is None:
                break
    if tool_call and task is None:
        try:
            name, args = _parse_tool(tool_call)
        except ValueError:
            # 模型生成大文件时可能把 tool arguments 截断；提高 token 再试一次。
            try:
                retry_messages = messages + [{
                    "role": "user",
                    "content": "上一次工具调用参数不是合法 JSON（可能被截断）。请重新生成完整合法的 JSON，write_file 必须包含完整 content；不要输出半截参数。"}]
                result = llm.chat(
                    messages=retry_messages, api_key=key,
                    model=model.get("model", ""), base_url=model.get("base_url", ""),
                    timeout=int(model.get("timeout_seconds", 120)), max_tokens=16384,
                    tool_choice="auto", tools=CHAT_TOOLS, thinking="disabled",
                )
                tool_call = _tool_call(result)
                if tool_call is None:
                    return {"task_id": "", "reply": "模型没有生成完整文件，请再发一次。",
                            "action": "error", "files": []}
                name, args = _parse_tool(tool_call)
            except Exception:
                return {"task_id": "", "reply": "文件没有生成成功：模型返回的参数不完整，请再发一次。",
                        "action": "error", "files": []}
        try:
            if name == "write_file":
                path = str(args.get("path") or "").strip()
                content = str(args.get("content") or "")
                if not path or not content:
                    raise ValueError("缺少 path 或 content")
                server.safe_path(path)
                server.write_file(path, content)
                summary = str(args.get("summary") or "").strip() or f"已生成 {path}"
                return {"task_id": "", "reply": summary + "\n\n已生成文件：" + path,
                        "action": "write_file", "files": [path]}
            if name == "create_task":
                title = str(args.get("title") or "").strip()[:60] or "新任务"
                instruction = str(args.get("instruction") or "").strip()
                if not instruction:
                    raise ValueError("缺少任务指令")
                from .tasks import Task
                existing = [x for x in server.store.tasks if x.id.startswith("UI-")]
                tid = f"UI-{len(existing) + 1:03d}"
                task_row = Task(tid, title, instruction=instruction,
                                profile="code",
                                acceptance={"commands": [], "assert_points": ["按聊天要求完成"]})
                server.store.add(task_row)
                started = False
                if not server.running:
                    server.start_run(tid, "run")
                    started = True
                return {"task_id": tid, "reply": f"已创建工作任务「{title}」并{'启动' if started else '加入队列'}。",
                        "action": "create_task", "files": [], "started": started}
        except Exception:  # noqa: BLE001 —— 工具失败回给用户，不把异常抛出
            return {"task_id": "", "reply": "文件/任务没有生成成功：参数或路径不合法，请再发一次。", "action": "error", "files": []}
    reply_text = (result.content or "").strip()
    if not reply_text:
        result = llm.chat(
            messages=messages + [{"role": "user",
                                   "content": "请直接给出回答，不要返回空内容。"}],
            api_key=key, model=model.get("model", ""),
            base_url=model.get("base_url", ""),
            timeout=int(model.get("timeout_seconds", 120)),
            max_tokens=8192,
            tool_choice="auto" if task is None else "none",
            tools=CHAT_TOOLS if task is None else None, thinking="disabled",
        )
        reply_text = (result.content or "").strip()
    if not reply_text:
        raise ValueError("模型返回空内容，请重试或切换模型")
    return {"task_id": getattr(task, "id", ""), "reply": reply_text}


def followup(server, task_id: str, text: str) -> dict:
    """写完后继续发指令：新建一个同标题任务，指令追加到上一版。"""
    text = str(text or "").strip()
    if not text:
        raise ValueError("指令不能为空")
    old = server.store.get(str(task_id or ""))
    if server.running:
        raise ValueError("已有任务在运行，等它结束再追加")
    existing = [t for t in server.store.tasks if t.id.startswith("UI-")]
    new_id = f"UI-{len(existing) + 1:03d}"
    from .tasks import Task
    instruction = (old.instruction + "\n\n[继续修改] " + text).strip()
    acceptance = dict(old.acceptance or {})
    if not acceptance.get("commands"):
        acceptance = {"commands": [], "assert_points": ["按追加指令完成"]}
    task = Task(new_id, old.title, instruction=instruction,
                profile=old.profile, acceptance=acceptance)
    server.store.add(task)
    server.start_run(new_id, "run")
    return {"ok": True, "task_id": new_id}


def session_reply(server, chat_id: str, message: str) -> dict:
    """通用会话：读历史、回答、把 user/assistant 落盘。"""
    data = chat_store.load(server.root, chat_id)
    if data is None:
        raise ValueError("会话不存在")
    history = data.get("messages") or []
    result = reply(server, "", message, history)
    chat_store.append(server.root, chat_id, "user", message)
    chat_store.append(server.root, chat_id, "assistant", result.get("reply", ""))
    return {"chat_id": chat_id, **result}


def task_session_reply(server, task_id: str, message: str,
                       skills: list | None = None) -> dict:
    """任务对话：先读持久化历史，再回答并落盘；切换任务/刷新后可恢复。"""
    task_id = str(task_id or "")
    if not task_id:
        raise ValueError("缺少 task_id")
    task = server.store.get(task_id)
    if task is None:
        raise ValueError(f"任务不存在: {task_id}")
    history = chat_store.task_load(server.root, task_id).get("messages") or []
    result = reply(server, task_id, message, history, skills or [])
    chat_store.task_append(server.root, task_id, "user", message)
    chat_store.task_append(server.root, task_id, "assistant", result.get("reply", ""))
    return {"task_id": task_id, **result}

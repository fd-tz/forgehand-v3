"""R77：通用多轮对话带历史。"""
from types import SimpleNamespace
import json

from src.harness import chat_api
from src.core import config as cfgmod


def test_general_chat_uses_history(monkeypatch, tmp_path):
    monkeypatch.setattr(cfgmod, "get_api_key", lambda: "sk-test")
    captured = {}

    class _Result:
        content = "好的"

    def fake_chat(**kw):
        captured["messages"] = kw["messages"]
        captured["thinking"] = kw.get("thinking")
        return _Result()

    monkeypatch.setattr(chat_api.llm, "chat", fake_chat)
    server = SimpleNamespace(config={"model": {"model": "m", "base_url": "u"}},
                             store=None)
    data = chat_api.reply(server, "", "继续", history=[
        {"role": "user", "content": "你好"},
        {"role": "assistant", "content": "你好，我是锻匠"},
    ])
    assert data["reply"] == "好的"
    roles = [m["role"] for m in captured["messages"]]
    assert roles[0] == "system"
    assert roles[-3:] == ["user", "assistant", "user"]
    assert captured["messages"][-1]["content"] == "继续"
    assert captured["thinking"] == "disabled"


def test_page_has_general_chat_entry():
    from src.harness.webui_page import PAGE
    assert "function newChat" in PAGE and "chatThread" in PAGE


def test_general_chat_can_write_file(monkeypatch, tmp_path):
    from src.harness import chat_api
    from src.core import config as cfgmod

    monkeypatch.setattr(cfgmod, "get_api_key", lambda: "sk-test")

    class R:
        content = ""
        tool_calls = [{"name": "write_file", "arguments": json.dumps({
            "path": "snake.html", "content": "<html>snake</html>"})}]

    monkeypatch.setattr(chat_api.llm, "chat", lambda **kw: R() if kw.get("tools") else SimpleNamespace(content="", tool_calls=[]))
    written = {}
    server = SimpleNamespace(config={"model": {"model": "m", "base_url": "u"}}, store=None,
                             safe_path=lambda rel: tmp_path / rel,
                             write_file=lambda path, content: written.update(path=path, content=content))
    data = chat_api.reply(server, "", "做一款贪吃蛇")
    assert data["action"] == "write_file"
    assert data["files"] == ["snake.html"]
    assert written["content"] == "<html>snake</html>"


def test_general_chat_can_create_task(monkeypatch, tmp_path):
    from src.harness import chat_api
    from src.core import config as cfgmod

    monkeypatch.setattr(cfgmod, "get_api_key", lambda: "sk-test")
    class R:
        content = ""
        tool_calls = [{"name": "create_task", "arguments": json.dumps({
            "title": "修贪吃蛇", "instruction": "改分数并跑测试"})}]
    monkeypatch.setattr(chat_api.llm, "chat", lambda **kw: R() if kw.get("tools") else SimpleNamespace(content="", tool_calls=[]))
    class Store:
        tasks = []
        def add(self, task): self.tasks.append(task)
    started = []
    server = SimpleNamespace(config={"model": {"model": "m", "base_url": "u"}},
                             store=Store(), running=False,
                             start_run=lambda tid, mode: started.append(tid))
    data = chat_api.reply(server, "", "改一下贪吃蛇")
    assert data["action"] == "create_task" and data["task_id"] == "UI-001"
    assert started == ["UI-001"]
    assert server.store.tasks[0].title == "修贪吃蛇"


def test_truncated_tool_args_retry_with_more_tokens(monkeypatch, tmp_path):
    from src.harness import chat_api
    from src.core import config as cfgmod
    monkeypatch.setattr(cfgmod, "get_api_key", lambda: "sk-test")
    calls = []
    class Bad:
        content = ""
        tool_calls = [{"name": "write_file", "arguments": '{"path":"snake.html","content":"'}]
    class Good:
        content = ""
        tool_calls = [{"name": "write_file", "arguments": json.dumps({
            "path": "snake.html", "content": "<html>ok</html>"})}]
    def fake_chat(**kw):
        calls.append(kw.get("max_tokens"))
        return Good() if kw.get("max_tokens") == 16384 else Bad()
    monkeypatch.setattr(chat_api.llm, "chat", fake_chat)
    written = {}
    server = SimpleNamespace(config={"model": {"model": "m", "base_url": "u"}}, store=None,
                             safe_path=lambda rel: tmp_path / rel,
                             write_file=lambda path, content: written.update(path=path, content=content))
    data = chat_api.reply(server, "", "做一款贪吃蛇")
    assert data["action"] == "write_file"
    assert calls == [8192, 16384]
    assert written["path"] == "snake.html"


def test_task_chat_persists_and_reloads(monkeypatch, tmp_path):
    from src.harness import chat_api, chat_store
    from src.harness.tasks import Task
    from src.core import config as cfgmod
    monkeypatch.setattr(cfgmod, "get_api_key", lambda: "sk-test")
    monkeypatch.setattr(chat_api, "_files", lambda *a: [])
    monkeypatch.setattr(chat_api.llm, "chat", lambda **kw: SimpleNamespace(content="pong", tool_calls=[]))
    class Store:
        def __init__(self): self.tasks = [Task("T-1", "测试任务", status="done")]
        def get(self, tid): return next((x for x in self.tasks if x.id == tid), None)
    server = SimpleNamespace(root=tmp_path, config={"model": {"model": "m", "base_url": "u"}},
                             store=Store(), project=tmp_path)
    data = chat_api.task_session_reply(server, "T-1", "你好")
    assert data["reply"] == "pong"
    rows = chat_store.task_load(tmp_path, "T-1")["messages"]
    assert [x["role"] for x in rows] == ["user", "assistant"]
    assert rows[0]["content"] == "你好" and rows[1]["content"] == "pong"


def test_generated_file_context_for_followup(tmp_path):
    from src.harness import chat_api
    (tmp_path / "snake.html").write_text("<html>snake</html>", encoding="utf-8")
    server = SimpleNamespace(project=tmp_path)
    ctx = chat_api._generated_context(server, [
        {"role": "assistant", "content": "已生成文件：snake.html"}])
    assert "snake.html" in ctx and "<html>snake</html>" in ctx

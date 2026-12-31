"""图形化编程：生成器 / 序列化 / 安全路径 / 运行器 / 静态资源 / 页面锚点。

口径与仓库其它测试一致：纯本地、不依赖模型 Key、不碰网络；
运行器测试真起一次受限子进程，验证 stdout 指令协议与停止/重置。
"""
import json
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from src.core import config as cfgmod
from src.harness import graphical, graphical_runtime, media
from src.harness.webui import UIServer
from src.harness.webui_page import PAGE

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "src" / "ui" / "vendor"


def _example(item_id="draw_square"):
    return json.loads(json.dumps(graphical.example(item_id)["workspace"]))


# ---------------- 1. 后端生成器 ----------------

def test_generate_python_is_valid_and_safe():
    code = graphical.generate_python(_example())
    compile(code, "<graphical>", "exec")          # 语法合法
    assert "fh.move(" in code and "fh.turn(" in code
    assert "fh.finish()" in code
    assert "# L" in code                          # 代码面板联动用的行号
    for banned in ("import os", "import socket", "eval(", "exec(",
                   "__import__", "open(", "subprocess", "while True"):
        assert banned not in code, f"生成代码出现危险片段: {banned}"


def test_generate_python_covers_nested_control_and_variables():
    code = graphical.generate_python(_example("whack_mole"))
    for token in ("for _fh_i", "fh.create_var", "fh.change_var",
                  "fh.say(", "fh.wait(", "fh.show(", "fh.hide("):
        assert token in code
    assert "fh.get_var(" in graphical.generate_python(_example())


def _first_number(blocks):
    for block in blocks:
        if block.get("type") == "fh_number":
            return block
        payload = block.get("next") or {}
        child = payload.get("block")
        if child:
            found = _first_number([child])
            if found:
                return found
        for holder in (block.get("inputs") or {}).values():
            child = holder.get("block")
            if child:
                found = _first_number([child])
                if found:
                    return found
    return None


def test_generator_rejects_injected_fields():
    ws = _example()
    number = _first_number(ws["blocks"]["blocks"])
    assert number is not None
    number["fields"]["NUM"] = "1; import os"
    code = graphical.generate_python(ws)
    assert "import os" not in code                # 数值被解析成数字，不拼接文本


def test_parse_instructions_ignores_noise_and_bad_json():
    text = "hello\nFH:{bad\nFH:" + json.dumps({"op": "move", "x": 1}) + "\n"
    result = graphical.parse_instructions(text)
    assert result == [{"op": "move", "x": 1}]
    assert graphical.parse_instructions("print(1)\n") == []


def test_parse_instructions_kills_non_finite_numbers():
    raw = 'FH:{"op":"var","vars":{"x":Infinity}}'
    assert graphical.parse_instructions(raw)[0]["vars"]["x"] == 0.0


# ---------------- 2. 工作区序列化 / 校验 ----------------

def test_serialize_workspace_is_stable_and_examples_valid():
    for item in graphical.examples():
        ws = item["workspace"]
        assert graphical.validate_workspace(ws) is ws
        assert graphical.serialize_workspace(ws) == graphical.serialize_workspace(ws)
        json.loads(graphical.serialize_workspace(ws))
    assert len(graphical.CATEGORIES) >= 7
    ids = [item["id"] for item in graphical.examples()]
    assert "draw_square" in ids and "whack_mole" in ids


@pytest.mark.parametrize("mutate", ["bad_type", "bad_field", "bad_input", "too_deep"])
def test_validate_workspace_rejects_bad_shapes(mutate):
    ws = json.loads(json.dumps(_example()))
    top = ws["blocks"]["blocks"][0]
    if mutate == "bad_type":
        top["type"] = "evil_block"
    elif mutate == "bad_field":
        top["fields"] = {"EXEC": "import os"}
    elif mutate == "bad_input":
        top["inputs"] = {"EXEC": {"block": {"type": "fh_show"}}}
    else:
        node = top
        for _ in range(graphical.MAX_DEPTH + 2):
            node["inputs"] = {"DO": {"block": {"type": "fh_show", "inputs": {}}}}
            node = node["inputs"]["DO"]["block"]
    with pytest.raises(graphical.GraphicalError):
        graphical.validate_workspace(ws)


def test_validate_workspace_bounds_block_count():
    ws = {"blocks": {"blocks": [
        {"type": "fh_show"} for _ in range(graphical.MAX_BLOCKS + 1)]}}
    with pytest.raises(graphical.GraphicalError, match="积木超过"):
        graphical.validate_workspace(ws)


# ---------------- 3. 安全路径 / 项目序列化 ----------------

@pytest.mark.parametrize("bad", ["../escape", "/abs", "a/b", ".harness",
                                 "a.json", "", "x" * 60, "a;rm -rf"])
def test_safe_name_rejects_traversal(bad):
    with pytest.raises(graphical.GraphicalError):
        graphical.safe_name(bad)


def test_project_roundtrip_and_delete(tmp_path):
    result = graphical.save_project(tmp_path, "我的作品", _example(), "我的作品")
    assert result["ok"] and result["path"] == "graphical/我的作品.json"
    assert (tmp_path / "graphical" / "我的作品.py").is_file()
    assert (tmp_path / "graphical" / "我的作品.json").is_file()
    loaded = graphical.load_project(tmp_path, "我的作品")
    assert loaded["workspace"] == _example()
    assert "fh.move(" in loaded["code"]
    assert graphical.list_projects(tmp_path)[0]["name"] == "我的作品"
    assert graphical.delete_project(tmp_path, "我的作品") is True
    assert graphical.list_projects(tmp_path) == []
    assert graphical.delete_project(tmp_path, "我的作品") is False


def test_load_project_rejects_traversal_and_bad_payload(tmp_path):
    (tmp_path / "graphical").mkdir()
    (tmp_path / "secret.txt").write_text("secret", encoding="utf-8")
    with pytest.raises(graphical.GraphicalError):
        graphical.load_project(tmp_path, "../secret")
    (tmp_path / "graphical" / "bad.json").write_text("{}", encoding="utf-8")
    with pytest.raises(graphical.GraphicalError, match="格式"):
        graphical.load_project(tmp_path, "bad")
    (tmp_path / "graphical" / "evil.json").write_text(json.dumps(
        {"version": 1, "name": "evil", "workspace":
         {"blocks": {"blocks": [{"type": "evil_block"}]}}}), encoding="utf-8")
    with pytest.raises(graphical.GraphicalError, match="未知积木"):
        graphical.load_project(tmp_path, "evil")


# ---------------- 4. 运行器 ----------------

def test_runtime_runs_generated_code_and_replays(tmp_path):
    runtime = graphical_runtime.GraphicalRuntime()
    result = runtime.run(tmp_path, _example())
    assert result["ok"] is True, result
    ops = [item["op"] for item in result["instructions"]]
    assert "move" in ops and "turn" in ops and "finish" in ops
    assert "for _fh_i" in result["code"]
    assert result["seconds"] < graphical_runtime.RUN_TIMEOUT
    assert runtime.state()["instructions"] == result["instructions"]
    assert runtime.stop()["status"] == "stopped"
    assert runtime.reset() == {"ok": True, "status": "idle", "instructions": []}


def test_runtime_rejects_unknown_blocks(tmp_path):
    runtime = graphical_runtime.GraphicalRuntime()
    with pytest.raises(graphical.GraphicalError):
        runtime.run(tmp_path, {"blocks": {"blocks": [{"type": "evil"}]}})


def test_runtime_credentials_not_in_child_env(tmp_path):
    """复用 sandbox 环境清洗：子进程读不到 API Key。"""
    import os

    from src.core import sandbox

    os.environ["DEEPSEEK_API_KEY"] = "sk-should-not-leak"
    script = tmp_path / "env_probe.py"
    script.write_text("import os; print(os.environ.get('DEEPSEEK_API_KEY', 'clean'))\n",
                      encoding="utf-8")
    try:
        proc = sandbox.spawn_command([__import__("sys").executable, str(script)], tmp_path)
        out, _ = proc.communicate(timeout=8)
        assert "sk-should-not-leak" not in out
    finally:
        os.environ.pop("DEEPSEEK_API_KEY", None)


# ---------------- 5. 静态资源 / 页面锚点 ----------------

@pytest.mark.parametrize("rel", [
    "blockly/blockly_compressed.js", "blockly/blocks_compressed.js",
    "blockly/python_compressed.js", "blockly/msg/zh-hans.js",
    "blockly/media/sprites.svg", "forgehand/blocks.js",
    "forgehand/app.js", "forgehand/graphical.css",
])
def test_vendored_assets_exist_and_are_served(rel):
    target = VENDOR / rel
    assert target.is_file() and target.stat().st_size > 100
    body, ctype = media.static_file(ROOT, rel)
    assert body == target.read_bytes()
    assert ctype


def test_static_file_keeps_traversal_and_type_gate():
    with pytest.raises(ValueError):
        media.static_file(ROOT, "forgehand/../../pyproject.toml")
    with pytest.raises(ValueError):
        media.static_file(ROOT, "forgehand/blocks.py")
    with pytest.raises(ValueError):
        media.static_file(ROOT, "forgehand/fake.svg")   # svg 只放行 blockly/media


def test_blockly_license_and_notice():
    text = (VENDOR / "blockly" / "LICENSE-2.0.txt").read_text(encoding="utf-8")
    assert "Apache License" in text
    assert "9.3.3" in (VENDOR / "blockly" / "NOTICE.txt").read_text(encoding="utf-8")


def test_page_has_graphical_entry_and_controls():
    for anchor in ("tabBtnGraphical", "paneGraphical", "showTab('graphical')",
                   "/static/blockly/blockly_compressed.js",
                   "/static/blockly/python_compressed.js",
                   "/static/forgehand/blocks.js", "/static/forgehand/app.js",
                   "/static/forgehand/graphical.css",
                   "id=\"ghGenerate\"", "id=\"ghRun\"", "id=\"ghStop\"",
                   "id=\"ghReset\"", "id=\"ghSave\"", "id=\"ghLoad\"",
                   "id=\"ghDelete\"", "id=\"ghExamples\"", "id=\"ghGuide\"",
                   "id=\"ghCode\"", "id=\"ghCanvas\"", "三步上手图形化编程"):
        assert anchor in PAGE, f"页面缺少锚点: {anchor}"
    assert "Forgehand" in PAGE


# ---------------- 6. HTTP 路由（走真实 UIServer） ----------------

def _request(base, path, data=None):
    body = None
    headers = {"X-Forgehand-CSRF": "1"}
    if data is not None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(base + path, data=body, headers=headers,
                                 method="POST" if data is not None else "GET")
    with urllib.request.urlopen(req, timeout=10) as response:
        return json.loads(response.read().decode("utf-8"))


def test_ui_graphical_api_endpoints(tmp_path):
    project = tmp_path / "proj"
    project.mkdir()
    server = UIServer(tmp_path, cfgmod.load_config(), project=project, port=0)
    base = server.start()
    try:
        state = _request(base, "/api/graphical/state")
        assert state["ok"] and len(state["examples"]) >= 2
        assert len(state["categories"]) >= 7
        example = _request(base, "/api/graphical/example?id=whack_mole")
        assert example["workspace"]
        generated = _request(base, "/api/graphical",
                             {"action": "generate", "name": "demo",
                              "workspace": _example()})
        assert "fh.move(" in generated["code"]
        assert (project / "graphical" / "demo.py").is_file()
        saved = _request(base, "/api/graphical",
                         {"action": "save", "name": "demo", "workspace": _example()})
        assert saved["ok"]
        loaded = _request(base, "/api/graphical/project?name=demo")
        assert loaded["workspace"] == _example()
        run = _request(base, "/api/graphical",
                       {"action": "run", "name": "demo", "workspace": _example()})
        assert run["ok"] and run["instructions"]
        assert _request(base, "/api/graphical", {"action": "stop"})["ok"]
        assert _request(base, "/api/graphical", {"action": "reset"})["instructions"] == []
        assert _request(base, "/api/graphical", {"action": "delete", "name": "demo"})["removed"]
        assert _request(base, "/api/graphical/preview")["ok"]
        with pytest.raises(urllib.error.HTTPError):
            _request(base, "/api/graphical", {"action": "run", "workspace":
                     {"blocks": {"blocks": [{"type": "evil_block"}]}}})
    finally:
        graphical_runtime.RUNTIME.reset()
        server.stop()


def test_expanded_blocks_generate_and_replay(tmp_path):
    num = lambda n: {"block": {"type": "fh_number", "fields": {"NUM": str(n)}}}
    goto = {"type": "fh_goto_xy", "inputs": {
        "X": {"block": {"type": "fh_random", "inputs": {"A": num(1), "B": num(5)}}},
        "Y": num(2)}}
    beep = {"type": "fh_beep", "next": {"block": goto}}
    pen = {"type": "fh_pen_up", "next": {"block": beep}}
    say = {"type": "fh_say_for", "inputs": {
        "TEXT": {"block": {"type": "fh_text", "fields": {"TEXT": "hi"}}},
        "SECONDS": num(1)}}
    ifelse = {"type": "fh_if_else", "inputs": {
        "COND": {"block": {"type": "fh_compare", "fields": {"OP": ">"},
                           "inputs": {"A": num(1), "B": num(0)}}},
        "DO": {"block": pen}, "ELSE": {"block": say}}}
    ws = {"blocks": {"blocks": [{"type": "fh_event_start",
                                  "inputs": {"DO": {"block": ifelse}}}]}}
    code = graphical.generate_python(ws)
    compile(code, "<graphical>", "exec")
    assert "if bool(" in code and "else:" in code and "fh.pen_up" in code and "fh.beep" in code
    assert "fh.random(" in code and "fh.say_for(" in code
    result = graphical_runtime.GraphicalRuntime().run(tmp_path, ws)
    assert result["ok"] and any(i["op"] == "beep" for i in result["instructions"])


def test_python_builtins_and_for_each(tmp_path):
    num = lambda n: {"block": {"type": "fh_number", "fields": {"NUM": str(n)}}}
    text = lambda s: {"block": {"type": "fh_text", "fields": {"TEXT": s}}}
    call = lambda fn, a=None, b=None: {"block": {"type": "fh_py_call", "fields": {"FN": fn},
        "inputs": {k: v for k, v in (("A", a), ("B", b)) if v is not None}}}
    p1 = {"type": "fh_py_print", "inputs": {"VALUE": call("len", text("abc"))},
          "next": {"block": {"type": "fh_for_each", "fields": {"VAR": "item"},
            "inputs": {"ITER": call("range", num(1), num(4)),
                       "DO": {"block": {"type": "fh_py_print", "inputs": {
                           "VALUE": call("str", {"block": {"type": "fh_var_get", "fields": {"VAR": "item"}}})}}}}}}}
    ws = {"blocks": {"blocks": [{"type": "fh_event_start", "inputs": {"DO": {"block": p1}}}]}}
    code = graphical.generate_python(ws)
    compile(code, "<graphical>", "exec")
    assert "len(" in code and "range(" in code and "for _fh_item" in code
    result = graphical_runtime.GraphicalRuntime().run(tmp_path, ws)
    assert result["ok"]
    says = [i.get("text") for i in result["instructions"] if i["op"] == "say"]
    assert says[:3] == ["3", "1", "2"]


def test_list_text_math_blocks(tmp_path):
    num = lambda n: {"block": {"type": "fh_number", "fields": {"NUM": str(n)}}}
    text = lambda s: {"block": {"type": "fh_text", "fields": {"TEXT": s}}}
    var = lambda n: {"block": {"type": "fh_var_get", "fields": {"VAR": n}}}
    def pr(value):
        return {"type": "fh_py_print", "inputs": {"VALUE": value}}
    chain = [
        {"type": "fh_var_set", "fields": {"VAR": "xs"},
         "inputs": {"VALUE": {"block": {"type": "fh_list_new"}}}},
        {"type": "fh_list_add", "inputs": {"LIST": var("xs"), "VALUE": text("a")}},
        {"type": "fh_list_add", "inputs": {"LIST": var("xs"), "VALUE": text("b")}},
        pr({"block": {"type": "fh_list_len", "inputs": {"LIST": var("xs")}}}),
        pr({"block": {"type": "fh_text_upper", "inputs": {"TEXT": text("hi")}}}),
        pr({"block": {"type": "fh_text_replace", "inputs": {
            "TEXT": text("hello"), "OLD": text("l"), "NEW": text("L")}}}),
        pr({"block": {"type": "fh_math", "fields": {"FN": "sqrt"},
                      "inputs": {"A": num(9)}}}),
    ]
    for a, b in zip(chain, chain[1:]):
        a["next"] = {"block": b}
    ws = {"blocks": {"blocks": [{"type": "fh_event_start",
                                  "inputs": {"DO": {"block": chain[0]}}}]}}
    code = graphical.generate_python(ws)
    compile(code, "<graphical>", "exec")
    result = graphical_runtime.GraphicalRuntime().run(tmp_path, ws)
    assert result["ok"]
    says = [i.get("text") for i in result["instructions"] if i["op"] == "say"]
    assert says[:4] == ["2", "HI", "heLLo", "3.0"]


def test_event_blocks_register_and_broadcast(tmp_path):
    text = lambda s: {"block": {"type": "fh_text", "fields": {"TEXT": s}}}
    emit = {"type": "fh_py_print", "inputs": {"VALUE": text("收到消息")}}
    start = {"type": "fh_event_start", "next": {"block": {
        "type": "fh_broadcast", "fields": {"MSG": "go"}}}}
    listener = {"type": "fh_event_message", "fields": {"MSG": "go"}, "next": {"block": emit}}
    ws = {"blocks": {"blocks": [start, listener]}}
    code = graphical.generate_python(ws)
    compile(code, "<graphical>", "exec")
    assert "fh.on(" in code and "fh.broadcast(" in code and "fh_runtime" in code
    result = graphical_runtime.GraphicalRuntime().run(tmp_path, ws)
    assert result["ok"]
    assert any(i["op"] == "say" and i.get("text") == "收到消息" for i in result["instructions"])

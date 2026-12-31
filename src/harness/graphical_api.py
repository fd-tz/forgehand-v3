"""图形化编程的 GET/POST 路由收口（webui.py 只加两行分支）。

与工作台其它 api 模块同风格：handler 拿到解析好的 query/data，
这里只做参数取值 + 调 graphical / graphical_runtime，不碰 HTTP 细节。
"""
from __future__ import annotations

from typing import Any

from . import graphical, graphical_runtime


def handle_get(outer: Any, path: str, query: dict[str, list[str]]) -> dict[str, Any]:
    if path == "/api/graphical/state":
        return {"ok": True,
                "categories": graphical.CATEGORIES,
                "examples": graphical.examples(),
                "projects": graphical.list_projects(outer.project),
                "runtime": graphical_runtime.RUNTIME.state()}
    if path == "/api/graphical/project":
        return graphical.load_project(
            outer.project, query.get("name", [""])[0])
    if path == "/api/graphical/preview":
        return {"ok": True, **graphical_runtime.RUNTIME.state()}
    if path == "/api/graphical/example":
        return graphical.example(query.get("id", [""])[0])
    raise ValueError("未知的图形化接口")


def handle_post(outer: Any, data: dict[str, Any]) -> dict[str, Any]:
    action = str(data.get("action", ""))
    workspace = data.get("workspace")
    name = str(data.get("name", "my_project"))
    if action == "generate":
        # "生成代码"：后端权威生成 + 落盘到项目，右侧代码面板展示同一份。
        code = graphical.generate_python(workspace)
        graphical.ensure_runtime(outer.project)
        path = graphical.project_path(outer.project, name, ".py")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(code, encoding="utf-8")
        return {"ok": True, "code": code,
                "path": path.relative_to(graphical.project_dir(outer.project).parent).as_posix()}
    if action == "save":
        return graphical.save_project(
            outer.project, name, workspace, str(data.get("title", "")))
    if action == "load":
        return graphical.load_project(outer.project, name)
    if action == "delete":
        return {"ok": True, "removed": graphical.delete_project(outer.project, name)}
    if action == "example":
        return graphical.example(str(data.get("id", "")))
    if action == "run":
        return graphical_runtime.RUNTIME.run(outer.project, workspace)
    if action == "stop":
        return graphical_runtime.RUNTIME.stop()
    if action == "reset":
        return graphical_runtime.RUNTIME.reset()
    raise ValueError(f"未知的图形化操作: {action}")

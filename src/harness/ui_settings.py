"""工作台设置：对话模型与界面语言（从 webui.py 外置以守住 800 行门禁）。"""
from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

from ..core import config as cfgmod
from . import i18n


OFFICIAL_HOSTS = {
    "api.deepseek.com", "api.openai.com", "open.bigmodel.cn",
    "dashscope.aliyuncs.com", "api.moonshot.cn",
}
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}


def validate_base_url(url: str, config: dict[str, Any] | None = None,
                      strict: bool = False) -> str:
    """统一模型地址校验；strict 用于插件接口，额外要求官方/白名单主机。"""
    raw = str(url or "").strip()
    parsed = urlparse(raw)
    if parsed.scheme not in ("https", "http") or not parsed.hostname:
        raise ValueError("接口地址必须是 http(s)://host")
    if parsed.username or parsed.password:
        raise ValueError("接口地址不能包含用户名或密码")
    host = (parsed.hostname or "").lower()
    if parsed.scheme == "http" and host not in LOCAL_HOSTS:
        raise ValueError("非本地模型地址必须使用 https://")
    if strict:
        allowed = {str(x).lower() for x in
                   ((config or {}).get("model") or {}).get("allowed_hosts") or []}
        if host not in (OFFICIAL_HOSTS | LOCAL_HOSTS | allowed):
            raise ValueError("插件模型地址不在允许的主机白名单内")
    return raw


def model_info(server) -> dict[str, Any]:
    model = dict(server.config.get("model") or {})
    return {"provider": model.get("provider", "deepseek"),
            "base_url": model.get("base_url", ""),
            "model": model.get("model", "")}


def save_model(server, data: dict[str, Any]) -> dict[str, Any]:
    base_url = str(data.get("base_url") or "").strip()
    model = str(data.get("model") or "").strip()
    base_url = validate_base_url(base_url, server.config)
    if not model or len(model) > 200:
        raise ValueError("模型名不能为空且不超过 200 字符")
    current = dict(server.config.get("model") or {})
    current.update(provider=str(data.get("provider") or "custom"),
                   base_url=base_url, model=model)
    server.config["model"] = current
    cfgmod.save_config(server.config, server.root)
    return model_info(server)


def i18n_info(server) -> dict[str, Any]:
    ui = server.config.get("ui") or {}
    return i18n.catalog(server.root, str(ui.get("language") or ""))


def save_lang(server, code: str) -> dict[str, Any]:
    catalog = i18n_info(server)
    if code not in catalog["locales"]:
        raise ValueError(f"不支持的语言: {code}")
    ui = dict(server.config.get("ui") or {})
    ui["language"] = code
    server.config["ui"] = ui
    cfgmod.save_config(server.config, server.root)
    return i18n_info(server)

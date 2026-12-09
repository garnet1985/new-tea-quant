"""Global 记忆：跨会话前提（preferences → style_rules）。"""

from __future__ import annotations

from typing import Any, Dict, List


def empty_global() -> Dict[str, Any]:
    return {
        "language": "",
        "style_rules": [],
        "default_behavior": {},
        "extra_context": "",
    }


def get_global_memory() -> Dict[str, Any]:
    """读 Global；style_rules 即 preferences.json。"""
    from core.modules.agent_legacy.core.code.memory.session_store import load_preferences

    out = empty_global()
    out["style_rules"] = list(load_preferences())
    return out


def replace_style_rules(rules: List[str]) -> Dict[str, Any]:
    from core.modules.agent_legacy.core.code.memory.session_store import replace_preferences

    replace_preferences(rules)
    return get_global_memory()


def remember_style_rule(rule: str) -> Dict[str, Any]:
    from core.modules.agent_legacy.core.code.memory.session_store import remember_preference

    remember_preference(rule)
    return get_global_memory()


def global_projection() -> str:
    g = get_global_memory()
    lines: List[str] = []
    rules = g.get("style_rules") if isinstance(g.get("style_rules"), list) else []
    if rules:
        lines.append("用户长期偏好：")
        for rule in rules:
            text = str(rule or "").strip()
            if text:
                lines.append(f"- {text}")
    extra = str(g.get("extra_context") or "").strip()
    if extra:
        if lines:
            lines.append("")
        lines.append("补充说明：")
        lines.append(extra)
    language = str(g.get("language") or "").strip()
    if language:
        if lines:
            lines.append("")
        lines.append(f"回答语言：{language}")
    return "\n".join(lines).strip()


__all__ = [
    "empty_global",
    "get_global_memory",
    "global_projection",
    "remember_style_rule",
    "replace_style_rules",
]

"""设置页槽位贡献（PROTOCOL：settings_nav / settings_content）。

``section=ai`` 挂在官方「AI 配置」页；不另开导航项（避免与 SETTINGS_TABS 撞车）。
文案用 locale key；BFF 出站时 ``Locale.t``。
"""

from __future__ import annotations

from typing import Any, Dict, List

from core.infra.ai.conf import defaults as ai_conf_defaults

MODULE_NAME = "infra.ai"
SETTINGS_SECTION = "ai"


def settings_nav_items() -> List[Dict[str, Any]]:
    """官方已有 /settings/ai，此处不贡献 nav。"""
    return []


def settings_content_items(section: str) -> List[Dict[str, Any]]:
    if str(section or "").strip() != SETTINGS_SECTION:
        return []
    conf = ai_conf_defaults()
    timeout = float(conf.get("timeout_seconds", 25.0))
    max_tokens = int(conf.get("max_tokens", 2048))
    temperature = float(conf.get("temperature", 0.2))
    return [
        {
            "id": "infra.ai.intro",
            "module": MODULE_NAME,
            "order": 100,
            "ui": {
                "type": "message",
                "title": "infra.ai.settings.intro_title",
                "body": "infra.ai.settings.intro_body",
                "status": "info",
            },
            "meta": {},
        },
        {
            "id": "infra.ai.complete_defaults",
            "module": MODULE_NAME,
            "order": 110,
            "ui": {
                "type": "section",
                "title": "infra.ai.settings.complete_title",
                "children": [
                    {
                        "type": "number",
                        "key": "timeout_seconds",
                        "label": "infra.ai.settings.timeout_label",
                        "value": timeout,
                        "min": 1,
                        "step": 1,
                    },
                    {
                        "type": "number",
                        "key": "max_tokens",
                        "label": "infra.ai.settings.max_tokens_label",
                        "value": max_tokens,
                        "integer": True,
                        "min": 1,
                    },
                    {
                        "type": "number",
                        "key": "temperature",
                        "label": "infra.ai.settings.temperature_label",
                        "value": temperature,
                        "min": 0,
                        "max": 2,
                        "step": 0.1,
                    },
                ],
            },
            "meta": {"conf_bind": True},
        },
    ]


__all__ = [
    "MODULE_NAME",
    "SETTINGS_SECTION",
    "settings_nav_items",
    "settings_content_items",
]

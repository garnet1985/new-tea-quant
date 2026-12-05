"""Locale 语言状态读写。"""

from __future__ import annotations

from typing import Any, Dict

from core.infra.locale import Locale


def get_locale_payload() -> Dict[str, Any]:
    body = Locale.status()
    body["api_version"] = 1
    return body


def set_locale_payload(lang: str) -> Dict[str, Any]:
    key = str(lang or "").strip()
    if not key:
        raise ValueError("lang_required")
    Locale.set_lang(key)
    return get_locale_payload()


def get_locale_messages_payload(*, prefix: str = "") -> Dict[str, Any]:
    """FED 壳文案：已译扁平 ``messages``（可选 prefix）。"""
    needle = str(prefix or "").strip()
    return {
        "api_version": 1,
        "lang": Locale.get_lang(),
        "prefix": needle,
        "messages": Locale.messages(prefix=needle),
    }


__all__ = [
    "get_locale_payload",
    "set_locale_payload",
    "get_locale_messages_payload",
]

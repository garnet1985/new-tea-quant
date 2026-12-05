"""Locale 门面 — 当前语言 + t()。"""

from __future__ import annotations

from typing import Any, ClassVar, Dict, List, Optional

from core.infra.locale.constants import (
    FALLBACK_LANG,
    LANG_UI,
    PRIMARY_LANGS,
    canonicalize_lang,
    missing_message_key,
)
from core.infra.locale.core import catalog as locale_catalog
from core.infra.locale.core import prefs as locale_prefs


class Locale:
    """全局文案：只查当前语言包；缺 key 返回 ``⟪key⟫``（不静默串其它语言）。"""

    _cache: ClassVar[Dict[str, Dict[str, str]]] = {}

    @classmethod
    def reload(cls) -> None:
        cls._cache.clear()

    @classmethod
    def get_lang(cls) -> str:
        return locale_prefs.get_lang()

    @classmethod
    def set_lang(cls, lang: str) -> str:
        """用户显式设语言（写入 prefs，覆盖系统探测默认）。"""
        value = locale_prefs.set_lang(lang)
        cls.reload()
        return value

    @classmethod
    def detect_system_lang(cls) -> Optional[str]:
        """探测宿主系统语言并映射到产品码；失败返回 None。"""
        from core.infra.locale.core.system_lang import detect_system_lang

        return detect_system_lang()

    @classmethod
    def available_langs(cls) -> List[str]:
        return locale_catalog.available_langs()

    @classmethod
    def ui_lang_codes(cls) -> List[str]:
        """产品切换器语言码（``PRIMARY_LANGS``；当前仅 en / zh_hans）。"""
        return list(PRIMARY_LANGS)

    @classmethod
    def _option_dict(cls, code: str) -> Dict[str, Any]:
        meta = LANG_UI.get(code) or {}
        short = str(meta.get("short") or code)
        return {
            "code": code,
            "label": str(meta.get("label") or code),
            "short": short,
            "flag": meta.get("flag"),
        }

    @classmethod
    def status(cls) -> Dict[str, Any]:
        """BFF / 切换器用：当前语言 + 可选项。"""
        return {
            "lang": cls.get_lang(),
            "available": [cls._option_dict(code) for code in cls.ui_lang_codes()],
        }

    @classmethod
    def _table(cls, lang: str) -> Dict[str, str]:
        key = canonicalize_lang(lang) or FALLBACK_LANG
        cached = cls._cache.get(key)
        if cached is not None:
            return cached
        table = locale_catalog.load_messages(key)
        cls._cache[key] = table
        return table

    @classmethod
    def t(cls, key: str, *, lang: Optional[str] = None) -> str:
        """解析文案 key；无格式化（v1）。缺词条 → ``⟪key⟫``。"""
        raw = str(key or "")
        token = raw.strip()
        if not token:
            return raw
        current = canonicalize_lang(lang) or cls.get_lang()
        table = cls._table(current)
        if token in table:
            return table[token]
        return missing_message_key(token)

    @classmethod
    def messages(cls, *, prefix: str = "", lang: Optional[str] = None) -> Dict[str, str]:
        """当前语言已译扁平表（不合并其它语言）。可选 ``prefix`` 过滤。"""
        current = canonicalize_lang(lang) or cls.get_lang()
        merged = dict(cls._table(current))
        needle = str(prefix or "").strip()
        if not needle:
            return merged
        return {key: value for key, value in merged.items() if key.startswith(needle)}


__all__ = ["Locale"]

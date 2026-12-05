"""Locale 内部常量。"""

from __future__ import annotations

# 产品默认语言 / loc() 缺语种时的内容兜底：中文（不是 en）
FALLBACK_LANG = "zh_hans"
PREFS_FILENAME = "locale.json"
PREFS_LANG_KEY = "lang"


def missing_message_key(key: str) -> str:
    """产品 ``Locale.t`` / FED 缺词条时的可见占位（不静默回落其它语言）。"""
    token = str(key or "").strip()
    return f"⟪{token}⟫" if token else "⟪⟫"

# 出站 UI 常见可译文案字段（BFF 薄 walk 用）
TRANSLATABLE_UI_KEYS = frozenset(
    {
        "title",
        "body",
        "label",
        "description",
        "placeholder",
        "text",
        "hint",
        "message",
    }
)

# 产品切换器主列表（当前仅中英）。其它语言可有 locale 目录/元数据，但不自动进切换器。
# flag = ISO 3166-1 alpha-2 → FED 本地圆形 SVG（HatScripts circle-flags）。
# 语言码一律小写 + underscore（zh_hans / zh_hant）；禁止大小写混用与连字符正式码。
# 切换器顺序：中文在上，英文在下
PRIMARY_LANGS = ("zh_hans", "en")
LANG_UI = {
    "zh_hans": {"label": "简体中文", "short": "简", "flag": "cn"},
    "en": {"label": "English", "short": "EN", "flag": "gb"},
    "zh_hant": {"label": "繁體中文", "short": "繁", "flag": "cn"},
    "de": {"label": "Deutsch", "short": "DE", "flag": "de"},
    "ja": {"label": "日本語", "short": "JA", "flag": "jp"},
    "fr": {"label": "Français", "short": "FR", "flag": "fr"},
    "ko": {"label": "한국어", "short": "KO", "flag": "kr"},
    "es": {"label": "Español", "short": "ES", "flag": "es"},
    "it": {"label": "Italiano", "short": "IT", "flag": "it"},
    "ru": {"label": "Русский", "short": "RU", "flag": "ru"},
    "pt": {"label": "Português", "short": "PT", "flag": "pt"},
    "nl": {"label": "Nederlands", "short": "NL", "flag": "nl"},
    "sv": {"label": "Svenska", "short": "SV", "flag": "se"},
    "pl": {"label": "Polski", "short": "PL", "flag": "pl"},
    "tr": {"label": "Türkçe", "short": "TR", "flag": "tr"},
    "id": {"label": "Bahasa Indonesia", "short": "ID", "flag": "id"},
    "hi": {"label": "हिन्दी", "short": "HI", "flag": "in"},
}


def canonicalize_lang(lang: str) -> str:
    """正式语言码：strip → ``-`` 改 ``_`` → 小写。旧 ``zh-Hans`` 等读入即归一。"""
    return str(lang or "").strip().replace("-", "_").lower()


__all__ = [
    "FALLBACK_LANG",
    "PREFS_FILENAME",
    "PREFS_LANG_KEY",
    "TRANSLATABLE_UI_KEYS",
    "PRIMARY_LANGS",
    "LANG_UI",
    "canonicalize_lang",
    "missing_message_key",
]

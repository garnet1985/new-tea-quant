"""Locale 内部常量。"""

FALLBACK_LANG = "en"
PREFS_FILENAME = "locale.json"
PREFS_LANG_KEY = "lang"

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
PRIMARY_LANGS = ("en", "zh-Hans")
LANG_UI = {
    "en": {"label": "English", "short": "EN", "flag": "gb"},
    "zh-Hans": {"label": "简体中文", "short": "简", "flag": "cn"},
    "zh-Hant": {"label": "繁體中文", "short": "繁", "flag": "cn"},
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

__all__ = [
    "FALLBACK_LANG",
    "PREFS_FILENAME",
    "PREFS_LANG_KEY",
    "TRANSLATABLE_UI_KEYS",
    "PRIMARY_LANGS",
    "LANG_UI",
]

"""跨平台探测宿主 UI / locale 语言，映射到产品 ``PRIMARY_LANGS``。"""

from __future__ import annotations

import locale
import logging
import os
import sys
from typing import Iterable, List, Optional

from core.infra.locale.constants import (
    FALLBACK_LANG,
    PRIMARY_LANGS,
    canonicalize_lang,
)

logger = logging.getLogger(__name__)

# Win32 primary language id（LANGID 低 10 bit）
_WIN_LANG_CHINESE = 0x04
_WIN_LANG_ENGLISH = 0x09


def _env_locale_tags() -> List[str]:
    tags: List[str] = []
    for key in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"):
        raw = str(os.environ.get(key) or "").strip()
        if not raw:
            continue
        # LANGUAGE 可能是 colon 列表：zh_CN:en_US
        for part in raw.replace(";", ":").split(":"):
            piece = str(part or "").strip()
            if piece:
                tags.append(piece)
    return tags


def _python_locale_tags() -> List[str]:
    tags: List[str] = []
    try:
        lang, _enc = locale.getlocale()
        if lang:
            tags.append(str(lang))
    except Exception as exc:
        logger.debug("locale.getlocale failed: %s", exc)
    try:
        current = locale.setlocale(locale.LC_CTYPE, None)
        if current and current not in ("C", "POSIX"):
            tags.append(str(current))
    except Exception as exc:
        logger.debug("locale.setlocale query failed: %s", exc)
    return tags


def _windows_locale_tags() -> List[str]:
    if sys.platform != "win32":
        return []
    tags: List[str] = []
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        # Vista+：GetUserDefaultLocaleName → "zh-CN"
        try:
            buf = ctypes.create_unicode_buffer(85)
            if int(kernel32.GetUserDefaultLocaleName(buf, len(buf))) > 0:
                name = str(buf.value or "").strip()
                if name:
                    tags.append(name)
        except Exception as exc:
            logger.debug("GetUserDefaultLocaleName failed: %s", exc)
        # UI 语言 LANGID
        try:
            langid = int(kernel32.GetUserDefaultUILanguage()) & 0xFFFF
            primary = langid & 0x3FF
            if primary == _WIN_LANG_CHINESE:
                # 产品仅维护 zh_hans；简繁系统都映到 zh_hans
                tags.append("zh")
            elif primary == _WIN_LANG_ENGLISH:
                tags.append("en")
            # windows_locale 表（若有）
            try:
                win_map = getattr(locale, "windows_locale", None) or {}
                mapped = win_map.get(langid)
                if mapped:
                    tags.append(str(mapped))
            except Exception:
                pass
        except Exception as exc:
            logger.debug("GetUserDefaultUILanguage failed: %s", exc)
    except Exception as exc:
        logger.debug("windows locale probe failed: %s", exc)
    return tags


def _normalize_tag(tag: str) -> str:
    raw = str(tag or "").strip().replace("-", "_")
    # en_US.UTF-8@euro → en_us
    raw = raw.split(".", 1)[0].split("@", 1)[0]
    return canonicalize_lang(raw)


def map_system_tag_to_product_lang(tag: str) -> Optional[str]:
    """把系统 locale 标签映射到 ``PRIMARY_LANGS``；无法识别返回 None。"""
    token = _normalize_tag(tag)
    if not token or token in ("c", "posix"):
        return None
    primary_set = set(PRIMARY_LANGS)
    if token in primary_set:
        return token
    # zh / zh_cn / zh_tw / zh_hans / zh_hant / chinese…
    head = token.split("_", 1)[0]
    if head == "zh" or token.startswith("zh_") or "chinese" in token:
        if "zh_hans" in primary_set:
            return "zh_hans"
        return None
    if head in primary_set:
        return head
    if head == "en" and "en" in primary_set:
        return "en"
    return None


def iter_system_locale_tags() -> Iterable[str]:
    """按优先级产出候选系统语言标签（未映射）。"""
    seen = set()
    for group in (_env_locale_tags(), _windows_locale_tags(), _python_locale_tags()):
        for tag in group:
            key = _normalize_tag(tag)
            if not key or key in seen:
                continue
            seen.add(key)
            yield tag


def detect_system_lang() -> Optional[str]:
    """探测宿主语言并映射到产品码（``en`` / ``zh_hans``）；失败返回 None。"""
    for tag in iter_system_locale_tags():
        mapped = map_system_tag_to_product_lang(tag)
        if mapped:
            return mapped
    return None


__all__ = [
    "detect_system_lang",
    "map_system_tag_to_product_lang",
    "iter_system_locale_tags",
]

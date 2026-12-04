"""从各启用模块 locale/<lang>/*.json 合并扁平文案表。"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Dict, Iterable, List

from core.infra.locale.constants import FALLBACK_LANG, canonicalize_lang
from core.infra.module_manager import ModuleManager

logger = logging.getLogger(__name__)


def _iter_lang_files(module_root: Path, lang: str) -> Iterable[Path]:
    lang_dir = module_root / "locale" / canonicalize_lang(lang)
    if not lang_dir.is_dir():
        return []
    return sorted(lang_dir.glob("*.json"))


def _load_flat_json(path: Path) -> Dict[str, str]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        logger.warning("locale file unreadable %s: %s", path, exc)
        return {}
    if not isinstance(raw, dict):
        logger.warning("locale file not an object: %s", path)
        return {}
    out: Dict[str, str] = {}
    for key, value in raw.items():
        k = str(key or "").strip()
        if not k:
            continue
        if isinstance(value, dict):
            logger.warning("locale nested object ignored key=%s file=%s", k, path)
            continue
        out[k] = str(value)
    return out


def load_messages(lang: str) -> Dict[str, str]:
    """合并启用模块的语言包；同 key 后写覆盖并告警。"""
    target = canonicalize_lang(lang) or FALLBACK_LANG
    merged: Dict[str, str] = {}
    for record in ModuleManager.list_modules():
        if record.health != "ok" or not record.enabled:
            continue
        for path in _iter_lang_files(record.root, target):
            chunk = _load_flat_json(path)
            for key, value in chunk.items():
                if key in merged and merged[key] != value:
                    logger.warning(
                        "locale key collision key=%s lang=%s module=%s",
                        key,
                        target,
                        record.name,
                    )
                merged[key] = value
    return merged


def available_langs() -> List[str]:
    found = set()
    for record in ModuleManager.list_modules():
        if record.health != "ok" or not record.enabled:
            continue
        locale_root = record.root / "locale"
        if not locale_root.is_dir():
            continue
        for child in locale_root.iterdir():
            if child.is_dir() and not child.name.startswith("."):
                found.add(canonicalize_lang(child.name))
    langs = sorted(found)
    if FALLBACK_LANG not in langs:
        langs.insert(0, FALLBACK_LANG)
    return langs


__all__ = ["load_messages", "available_langs"]

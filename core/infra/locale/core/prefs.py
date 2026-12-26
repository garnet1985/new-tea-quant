"""当前语言：userspace/system/config/prefs/locale.json。"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, Optional

from core.infra.locale.conf import defaults as locale_defaults
from core.infra.locale.constants import (
    FALLBACK_LANG,
    PREFS_FILENAME,
    PREFS_LANG_KEY,
    canonicalize_lang,
)

logger = logging.getLogger(__name__)


def prefs_path() -> Optional[Path]:
    try:
        from core.infra.project_context import ProjectContext

        return ProjectContext.path.get_user_prefs_root() / PREFS_FILENAME
    except Exception as exc:
        logger.debug("locale prefs path unavailable: %s", exc)
        return None


def _read() -> Dict[str, Any]:
    path = prefs_path()
    if path is None or not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return raw if isinstance(raw, dict) else {}
    except Exception as exc:
        logger.debug("locale prefs read failed: %s", exc)
        return {}


def _write(data: Dict[str, Any]) -> None:
    path = prefs_path()
    if path is None:
        raise RuntimeError("locale_prefs_unavailable")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def default_lang() -> str:
    """无用户 prefs 时的默认语言。

    中文系统 → ``zh_hans``；否则 conf / 产品兜底 ``zh_hans``（不因英文 OS 默认切 en）。
    不写盘；用户 ``set_lang`` 之后以 prefs 为准。
    """
    from core.infra.locale.core.system_lang import detect_system_lang

    detected = detect_system_lang()
    if detected == "zh_hans":
        return "zh_hans"
    conf = locale_defaults()
    raw = canonicalize_lang(str(conf.get("default_lang") or FALLBACK_LANG))
    return raw or FALLBACK_LANG


def get_lang() -> str:
    data = _read()
    raw = canonicalize_lang(str(data.get(PREFS_LANG_KEY) or ""))
    if not raw:
        return default_lang()
    # 旧 prefs（zh-Hans 等）读到即归一写回，不长期双码
    stored = str(data.get(PREFS_LANG_KEY) or "").strip()
    if stored and stored != raw:
        try:
            set_lang(raw)
        except Exception as exc:
            logger.debug("locale prefs normalize write skipped: %s", exc)
    return raw


def set_lang(lang: str) -> str:
    """用户显式选择：写入 prefs，之后覆盖系统探测默认。"""
    key = canonicalize_lang(lang)
    if not key:
        raise ValueError("lang_required")
    data = dict(_read())
    data[PREFS_LANG_KEY] = key
    _write(data)
    return key


__all__ = ["prefs_path", "default_lang", "get_lang", "set_lang"]

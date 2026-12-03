"""当前语言：userspace/system/prefs/locale.json。"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, Optional

from core.infra.locale.conf import defaults as locale_defaults
from core.infra.locale.constants import FALLBACK_LANG, PREFS_FILENAME, PREFS_LANG_KEY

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
    conf = locale_defaults()
    raw = str(conf.get("default_lang") or FALLBACK_LANG).strip()
    return raw or FALLBACK_LANG


def get_lang() -> str:
    data = _read()
    raw = str(data.get(PREFS_LANG_KEY) or "").strip()
    return raw or default_lang()


def set_lang(lang: str) -> str:
    key = str(lang or "").strip()
    if not key:
        raise ValueError("lang_required")
    data = dict(_read())
    data[PREFS_LANG_KEY] = key
    _write(data)
    return key


__all__ = ["prefs_path", "default_lang", "get_lang", "set_lang"]

"""记下上次看到的 pro 身份。只在「不是 pro → pro」时清掉假定截止日。"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

_PREFS_NAME = "member_tier.json"
_WAS_PRO = "was_pro"


def note_pro_transition(is_pro: bool) -> Optional[str]:
    """返回这次清掉的假定截止日；没有清理则返回 None。

    第一次见到身份只记下，不清。降级只改记号，不改 data.json。
    """
    now = bool(is_pro)
    prefs = _read_prefs()
    if _WAS_PRO not in prefs:
        _write_prefs({_WAS_PRO: now})
        return None
    was = bool(prefs.get(_WAS_PRO))
    if was == now:
        return None
    _write_prefs({_WAS_PRO: now})
    if was or not now:
        return None
    return _clear_assumed_cutoff()


def last_known_pro() -> Optional[bool]:
    """还没记过身份时返回 None。"""
    prefs = _read_prefs()
    if _WAS_PRO not in prefs:
        return None
    return bool(prefs.get(_WAS_PRO))


def _prefs_path():
    from core.infra.project_context import ProjectContext

    return ProjectContext.path.get_user_prefs_root() / _PREFS_NAME


def _read_prefs() -> Dict[str, Any]:
    path = _prefs_path()
    if not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return raw if isinstance(raw, dict) else {}


def _write_prefs(data: Dict[str, Any]) -> None:
    path = _prefs_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _clear_assumed_cutoff() -> Optional[str]:
    from core.infra.project_context import ProjectContext

    path = ProjectContext.path.get_user_config_root() / "data.json"
    if not path.is_file():
        return None
    try:
        loaded = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("读取 data.json 失败，未清假定截止日: %s", exc)
        return None
    if not isinstance(loaded, dict):
        return None
    raw = loaded.get("assumed_latest_completed_trading_date")
    text = str(raw).strip().replace("-", "")[:8] if raw is not None else ""
    if not text or text in ("null", "None"):
        return None
    loaded["assumed_latest_completed_trading_date"] = None
    path.write_text(json.dumps(loaded, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    logger.info("已取消假定截止日 %s", text)
    return text

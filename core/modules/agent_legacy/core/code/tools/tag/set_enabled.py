"""set_tag_enabled：薄封装 Tag.set_enabled。"""

from __future__ import annotations

from typing import Any, Dict

from core.modules.agent_legacy.core.code.tools.tag._tag_key import parse_tag_key, tag_folder
from core.modules.tag import Tag


def set_tag_enabled(arguments: Dict[str, Any]) -> Dict[str, Any]:
    """改写标签 settings.py 的 is_enabled。"""
    args = dict(arguments or {})
    enabled = args.get("is_enabled")
    if not isinstance(enabled, bool):
        return {"ok": False, "error": "is_enabled 须为布尔"}
    parsed = parse_tag_key(args, only={"key", "is_enabled"})
    if isinstance(parsed, dict):
        return parsed
    located = tag_folder(parsed)
    if isinstance(located, dict):
        return located
    folder, _relative = located
    if not folder.is_dir():
        return {"ok": False, "key": parsed, "error": f"标签不存在: {parsed}"}
    try:
        updated = Tag.set_enabled(parsed, enabled)
    except Exception as exc:
        return {"ok": False, "key": parsed, "error": str(exc)}
    key = str((updated or {}).get("key") or parsed).strip()
    is_on = bool((updated or {}).get("is_enabled"))
    return {
        "ok": True,
        "key": key,
        "is_enabled": is_on,
        "note": "已启用，可跑打标。" if is_on else "已禁用；跑打标前需先启用。",
    }

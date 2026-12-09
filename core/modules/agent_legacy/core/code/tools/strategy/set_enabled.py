"""set_strategy_enabled：薄封装 Strategy.set_enabled。"""

from __future__ import annotations

from typing import Any, Dict

from core.modules.agent_legacy.core.code.tools.strategy._strategy_key import (
    parse_strategy_key,
    strategy_folder,
)
from core.modules.strategy import Strategy


def set_strategy_enabled(arguments: Dict[str, Any]) -> Dict[str, Any]:
    """改写策略 settings.py 的 is_enabled。"""
    args = dict(arguments or {})
    enabled = args.get("is_enabled")
    if not isinstance(enabled, bool):
        return {"ok": False, "error": "is_enabled 须为布尔"}
    parsed = parse_strategy_key(args, only={"key", "is_enabled"})
    if isinstance(parsed, dict):
        return parsed
    located = strategy_folder(parsed)
    if isinstance(located, dict):
        return located
    folder, _relative = located
    if not folder.is_dir():
        return {"ok": False, "key": parsed, "error": f"策略不存在: {parsed}"}
    try:
        updated = Strategy.set_enabled(parsed, enabled)
    except Exception as exc:
        return {"ok": False, "key": parsed, "error": str(exc)}
    key = str((updated or {}).get("key") or parsed).strip()
    is_on = bool((updated or {}).get("is_enabled"))
    return {
        "ok": True,
        "key": key,
        "is_enabled": is_on,
        "note": "已启用，可跑回测/扫描。" if is_on else "已禁用；跑批前需先启用。",
    }

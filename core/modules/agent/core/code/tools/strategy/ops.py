"""strategy_ops：合并策略写作域 create/write/validate/enable/patch/rolling。"""

from __future__ import annotations

from typing import Any, Dict

from core.modules.agent.core.code.tools.strategy import create_strategy as create_mod
from core.modules.agent.core.code.tools.strategy import patch_settings as patch_mod
from core.modules.agent.core.code.tools.strategy import set_enabled as enable_mod
from core.modules.agent.core.code.tools.strategy import validate_strategy as validate_mod
from core.modules.agent.core.code.tools.strategy import (
    validate_strategy_rolling as validate_rolling_mod,
)
from core.modules.agent.core.code.tools.strategy import write_strategy_files as write_mod
from core.modules.agent.core.code.tools.strategy import (
    write_strategy_rolling as write_rolling_mod,
)

_ACTION_ALIASES: Dict[str, str] = {
    "create": "create",
    "scaffold": "create",
    "write": "write",
    "write_files": "write",
    "validate": "validate",
    "enable": "enable",
    "set_enabled": "enable",
    "patch": "patch",
    "patch_settings": "patch",
    "write_rolling": "write_rolling",
    "validate_rolling": "validate_rolling",
}

_HANDLER_ATTRS: Dict[str, tuple[object, str]] = {
    "create": (create_mod, "create_strategy"),
    "write": (write_mod, "write_strategy_files"),
    "validate": (validate_mod, "validate_strategy"),
    "enable": (enable_mod, "set_strategy_enabled"),
    "patch": (patch_mod, "patch_strategy_settings"),
    "write_rolling": (write_rolling_mod, "write_strategy_rolling"),
    "validate_rolling": (validate_rolling_mod, "validate_strategy_rolling"),
}

STRATEGY_OPS_ACTIONS = frozenset(_HANDLER_ATTRS)

_PASSTHROUGH: Dict[str, frozenset[str]] = {
    "create": frozenset({"key"}),
    "write": frozenset(
        {"key", "strategy_py", "settings_py", "attribution_py"}
    ),
    "validate": frozenset({"key"}),
    "enable": frozenset({"key", "is_enabled"}),
    "patch": frozenset({"key", "patch"}),
    "write_rolling": frozenset({"key", "rolling_py"}),
    "validate_rolling": frozenset({"key"}),
}


def strategy_ops(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """统一策略写作操作。``action`` 见 STRATEGY_OPS_ACTIONS。"""
    args = dict(arguments or {})
    raw = args.pop("action", None)
    action_key = str(raw or "").strip().lower()
    if not action_key:
        return {
            "ok": False,
            "error": (
                "缺少 action。"
                f"可选: {', '.join(sorted(STRATEGY_OPS_ACTIONS))}"
            ),
        }
    canonical = _ACTION_ALIASES.get(action_key)
    if not canonical:
        return {
            "ok": False,
            "error": (
                f"未知 action={action_key!r}。"
                f"可选: {', '.join(sorted(STRATEGY_OPS_ACTIONS))}"
            ),
        }

    allowed = _PASSTHROUGH[canonical]
    extra = set(args) - allowed
    if extra:
        return {
            "ok": False,
            "error": (
                f"action={canonical} 不支持的参数: {', '.join(sorted(extra))}"
            ),
        }

    mod, attr = _HANDLER_ATTRS[canonical]
    out = getattr(mod, attr)(args)
    if isinstance(out, dict) and out.get("ok"):
        out = dict(out)
        out.setdefault("action", canonical)
    return out

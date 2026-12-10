"""series_ops：合并序列关系 create/write/validate/run。"""

from __future__ import annotations

from typing import Any, Dict

from core.modules.agent.core.code.tools.series_relation import (
    create_series_relation as create_mod,
)
from core.modules.agent.core.code.tools.series_relation import (
    run_series_relation as run_mod,
)
from core.modules.agent.core.code.tools.series_relation import (
    validate_series_relation as validate_mod,
)
from core.modules.agent.core.code.tools.series_relation import (
    write_series_relation_settings as write_mod,
)

_ACTION_ALIASES: Dict[str, str] = {
    "create": "create",
    "scaffold": "create",
    "write": "write",
    "validate": "validate",
    "run": "run",
    "start": "run",
}

_HANDLER_ATTRS: Dict[str, tuple[object, str]] = {
    "create": (create_mod, "create_series_relation"),
    "write": (write_mod, "write_series_relation_settings"),
    "validate": (validate_mod, "validate_series_relation"),
    "run": (run_mod, "run_series_relation"),
}

SERIES_OPS_ACTIONS = frozenset(_HANDLER_ATTRS)

_PASSTHROUGH: Dict[str, frozenset[str]] = {
    "create": frozenset({"key", "display_name"}),
    "write": frozenset({"key", "settings_py"}),
    "validate": frozenset({"key"}),
    "run": frozenset({"key"}),
}


def series_ops(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """统一序列关系操作。``action`` 见 SERIES_OPS_ACTIONS。"""
    args = dict(arguments or {})
    raw = args.pop("action", None)
    action_key = str(raw or "").strip().lower()
    if not action_key:
        return {
            "ok": False,
            "error": (
                "缺少 action。"
                f"可选: {', '.join(sorted(SERIES_OPS_ACTIONS))}"
            ),
        }
    canonical = _ACTION_ALIASES.get(action_key)
    if not canonical:
        return {
            "ok": False,
            "error": (
                f"未知 action={action_key!r}。"
                f"可选: {', '.join(sorted(SERIES_OPS_ACTIONS))}"
            ),
        }
    extra = set(args) - _PASSTHROUGH[canonical]
    if extra:
        return {
            "ok": False,
            "error": f"action={canonical} 不支持的参数: {', '.join(sorted(extra))}",
        }
    mod, attr = _HANDLER_ATTRS[canonical]
    out = getattr(mod, attr)(args)
    if isinstance(out, dict) and out.get("ok"):
        out = dict(out)
        out.setdefault("action", canonical)
    return out

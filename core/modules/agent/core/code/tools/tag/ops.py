"""tag_ops：合并标签 create/write/validate/enable/start。"""

from __future__ import annotations

from typing import Any, Dict

from core.modules.agent.core.code.tools.tag import background_run as start_mod
from core.modules.agent.core.code.tools.tag import create_tag as create_mod
from core.modules.agent.core.code.tools.tag import set_enabled as enable_mod
from core.modules.agent.core.code.tools.tag import validate_tag as validate_mod
from core.modules.agent.core.code.tools.tag import write_tag_files as write_mod

_ACTION_ALIASES: Dict[str, str] = {
    "create": "create",
    "scaffold": "create",
    "write": "write",
    "write_files": "write",
    "validate": "validate",
    "enable": "enable",
    "set_enabled": "enable",
    "start": "start",
    "run": "start",
}

_HANDLER_ATTRS: Dict[str, tuple[object, str]] = {
    "create": (create_mod, "create_tag"),
    "write": (write_mod, "write_tag_files"),
    "validate": (validate_mod, "validate_tag"),
    "enable": (enable_mod, "set_tag_enabled"),
    "start": (start_mod, "start_tag"),
}

TAG_OPS_ACTIONS = frozenset(_HANDLER_ATTRS)

_PASSTHROUGH: Dict[str, frozenset[str]] = {
    "create": frozenset({"key"}),
    "write": frozenset({"key", "tag_py", "settings_py"}),
    "validate": frozenset({"key"}),
    "enable": frozenset({"key", "is_enabled"}),
    "start": frozenset({"key"}),
}


def tag_ops(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """统一标签操作。``action`` 见 TAG_OPS_ACTIONS。"""
    args = dict(arguments or {})
    raw = args.pop("action", None)
    action_key = str(raw or "").strip().lower()
    if not action_key:
        return {
            "ok": False,
            "error": (
                "缺少 action。"
                f"可选: {', '.join(sorted(TAG_OPS_ACTIONS))}"
            ),
        }
    canonical = _ACTION_ALIASES.get(action_key)
    if not canonical:
        return {
            "ok": False,
            "error": (
                f"未知 action={action_key!r}。"
                f"可选: {', '.join(sorted(TAG_OPS_ACTIONS))}"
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

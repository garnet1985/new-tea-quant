"""post_process_ops：合并 adapter / processor / control 操作。"""

from __future__ import annotations

from typing import Any, Dict

from core.modules.agent.core.code.tools.post_process import create_adapter as ca
from core.modules.agent.core.code.tools.post_process import create_processor as cp
from core.modules.agent.core.code.tools.post_process import enable as en
from core.modules.agent.core.code.tools.post_process import run_post_process as run_mod
from core.modules.agent.core.code.tools.post_process import validate_adapter as va
from core.modules.agent.core.code.tools.post_process import validate_processor as vp
from core.modules.agent.core.code.tools.post_process import write_adapter_files as wa
from core.modules.agent.core.code.tools.post_process import write_processor as wp

_RESOURCE_ALIASES: Dict[str, str] = {
    "adapter": "adapter",
    "processor": "processor",
    "control": "control",
    "run_flag": "control",
    "pipeline": "control",
}

_ACTION_ALIASES: Dict[str, str] = {
    "create": "create",
    "write": "write",
    "validate": "validate",
    "enable": "enable",
    "set_enabled": "enable",
    "set_run": "set_run",
    "get_run": "get_run",
    "run": "run",
}

_HANDLERS: Dict[str, Dict[str, tuple[object, str]]] = {
    "adapter": {
        "create": (ca, "create_post_process_adapter"),
        "write": (wa, "write_post_process_adapter_files"),
        "validate": (va, "validate_post_process_adapter"),
    },
    "processor": {
        "create": (cp, "create_post_process_processor"),
        "write": (wp, "write_post_process_processor"),
        "validate": (vp, "validate_post_process_processor"),
        "enable": (en, "set_post_processor_enabled"),
    },
    "control": {
        "set_run": (en, "set_post_process_run_enabled"),
        "get_run": (en, "get_post_process_run_enabled"),
        "run": (run_mod, "run_post_process"),
    },
}

POST_PROCESS_RESOURCES = frozenset(_HANDLERS)

_PASSTHROUGH: Dict[str, Dict[str, frozenset[str]]] = {
    "adapter": {
        "create": frozenset({"name", "module", "display_name"}),
        "write": frozenset({"name", "adapter_py", "settings_py"}),
        "validate": frozenset({"name"}),
    },
    "processor": {
        "create": frozenset(
            {"key", "module", "name", "adapter_name", "is_enabled"}
        ),
        "write": frozenset({"key", "json_body"}),
        "validate": frozenset({"key"}),
        "enable": frozenset({"key", "is_enabled"}),
    },
    "control": {
        "set_run": frozenset({"enabled"}),
        "get_run": frozenset(),
        "run": frozenset(
            {"processor_key", "strategy_key", "date", "limit"}
        ),
    },
}


def post_process_ops(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """统一后处理操作。``resource`` + ``action``。"""
    args = dict(arguments or {})
    raw_resource = args.pop("resource", None)
    raw_action = args.pop("action", None)
    resource_key = str(raw_resource or "").strip().lower()
    action_key = str(raw_action or "").strip().lower()
    if not resource_key:
        return {
            "ok": False,
            "error": (
                "缺少 resource。"
                f"可选: {', '.join(sorted(POST_PROCESS_RESOURCES))}"
            ),
        }
    if not action_key:
        return {
            "ok": False,
            "error": "缺少 action（随 resource 不同：create/write/validate/enable/set_run/get_run/run）",
        }
    resource = _RESOURCE_ALIASES.get(resource_key)
    if not resource:
        return {
            "ok": False,
            "error": f"未知 resource={resource_key!r}",
        }
    canonical = _ACTION_ALIASES.get(action_key)
    if not canonical:
        return {"ok": False, "error": f"未知 action={action_key!r}"}
    handlers = _HANDLERS[resource]
    if canonical not in handlers:
        return {
            "ok": False,
            "error": (
                f"resource={resource} 不支持 action={canonical}。"
                f"可选: {', '.join(sorted(handlers))}"
            ),
        }
    allowed = _PASSTHROUGH[resource][canonical]
    extra = set(args) - allowed
    if extra:
        return {
            "ok": False,
            "error": (
                f"resource={resource} action={canonical} 不支持的参数: "
                f"{', '.join(sorted(extra))}"
            ),
        }
    mod, attr = handlers[canonical]
    out = getattr(mod, attr)(args)
    if isinstance(out, dict) and out.get("ok"):
        out = dict(out)
        out.setdefault("resource", resource)
        out.setdefault("action", canonical)
    return out

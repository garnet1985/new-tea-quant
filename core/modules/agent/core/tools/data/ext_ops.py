"""data_ext_ops：合并 table / data_source / data_contract 写作操作。"""

from __future__ import annotations

from typing import Any, Dict

from core.modules.agent.core.tools.data import create_data_contract as dc_create
from core.modules.agent.core.tools.data import create_data_source as ds_create
from core.modules.agent.core.tools.data import create_table as table_create
from core.modules.agent.core.tools.data import (
    ensure_physical_table as table_ensure,
)
from core.modules.agent.core.tools.data import (
    register_data_contract_key as dc_register,
)
from core.modules.agent.core.tools.data import (
    register_data_source as ds_register,
)
from core.modules.agent.core.tools.data import (
    validate_data_contract as dc_validate,
)
from core.modules.agent.core.tools.data import (
    validate_data_source as ds_validate,
)
from core.modules.agent.core.tools.data import validate_table as table_validate
from core.modules.agent.core.tools.data import (
    write_data_contract_files as dc_write,
)
from core.modules.agent.core.tools.data import (
    write_data_source_files as ds_write,
)
from core.modules.agent.core.tools.data import write_table_files as table_write

_RESOURCES = frozenset({"table", "data_source", "data_contract"})
_ACTIONS = frozenset({"create", "write", "validate", "register", "ensure"})

_HANDLERS: Dict[str, Dict[str, tuple[object, str]]] = {
    "table": {
        "create": (table_create, "create_table"),
        "write": (table_write, "write_table_files"),
        "validate": (table_validate, "validate_table"),
        "ensure": (table_ensure, "ensure_physical_table"),
    },
    "data_source": {
        "create": (ds_create, "create_data_source"),
        "write": (ds_write, "write_data_source_files"),
        "validate": (ds_validate, "validate_data_source"),
        "register": (ds_register, "register_data_source"),
    },
    "data_contract": {
        "create": (dc_create, "create_data_contract"),
        "write": (dc_write, "write_data_contract_files"),
        "validate": (dc_validate, "validate_data_contract"),
        "register": (dc_register, "register_data_contract_key"),
    },
}

DATA_EXT_RESOURCES = frozenset(_HANDLERS)

_PASSTHROUGH: Dict[str, Dict[str, frozenset[str]]] = {
    "table": {
        "create": frozenset({"key", "module", "kind", "table_name"}),
        "write": frozenset({"key", "schema_py", "model_py"}),
        "validate": frozenset({"key"}),
        "ensure": frozenset({"key"}),
    },
    "data_source": {
        "create": frozenset({"key", "module", "hooks_class_name"}),
        "write": frozenset({"key", "handler_py", "settings_py"}),
        "validate": frozenset({"key"}),
        "register": frozenset(
            {"key", "handler", "is_enabled", "depends_on", "weight"}
        ),
    },
    "data_contract": {
        "create": frozenset(
            {
                "key",
                "module",
                "data_key",
                "const_name",
                "contract_type",
                "scope",
                "list_data_key",
                "display_name",
            }
        ),
        "write": frozenset(
            {
                "key",
                "declaration_py",
                "contract_py",
                "issued_py",
                "schema_py",
            }
        ),
        "validate": frozenset({"key", "reload"}),
        "register": frozenset({"const_name", "data_key"}),
    },
}


def data_ext_ops(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """统一 data_ext 写作。``resource`` + ``action``；table 的表种类仍用 ``kind``。"""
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
                f"可选: {', '.join(sorted(DATA_EXT_RESOURCES))}"
            ),
        }
    if not action_key:
        return {
            "ok": False,
            "error": "缺少 action。可选: create | write | validate | register | ensure",
        }

    if resource_key not in _RESOURCES:
        return {
            "ok": False,
            "error": (
                f"未知 resource={resource_key!r}。"
                f"可选: {', '.join(sorted(DATA_EXT_RESOURCES))}"
            ),
        }
    if action_key not in _ACTIONS:
        return {"ok": False, "error": f"未知 action={action_key!r}"}
    resource = resource_key
    canonical = action_key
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

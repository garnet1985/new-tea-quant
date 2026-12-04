"""typed 扩展开关后端注册表（业务模块注册；Manager 不 import modules.*）。"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from core.infra.module_manager.constants import TYPED_NAME_PREFIX
from core.infra.module_manager.contracts import ModuleRecord, TypedEnabledBackend

_backends: Dict[str, TypedEnabledBackend] = {}


def register_typed_backend(backend: TypedEnabledBackend) -> None:
    kind = str(getattr(backend, "kind", "") or "").strip()
    if not kind:
        raise ValueError("typed_backend_kind_required")
    _backends[kind] = backend


def unregister_typed_backend(kind: str) -> None:
    _backends.pop(str(kind or "").strip(), None)


def clear_typed_backends() -> None:
    _backends.clear()


def list_typed_backends() -> List[str]:
    return sorted(_backends.keys())


def parse_typed_name(name: str) -> Optional[Tuple[str, str]]:
    """``typed.<kind>.<key>`` → (kind, key)；否则 None。"""
    raw = str(name or "").strip()
    if not raw.startswith(TYPED_NAME_PREFIX):
        return None
    rest = raw[len(TYPED_NAME_PREFIX) :]
    if "." not in rest:
        return None
    kind, key = rest.split(".", 1)
    kind = kind.strip()
    key = key.strip()
    if not kind or not key:
        return None
    return kind, key


def typed_module_name(kind: str, key: str) -> str:
    return f"{TYPED_NAME_PREFIX}{str(kind).strip()}.{str(key).strip()}"


def get_backend(kind: str) -> Optional[TypedEnabledBackend]:
    return _backends.get(str(kind or "").strip())


def list_typed_records() -> List[ModuleRecord]:
    out: List[ModuleRecord] = []
    for kind in sorted(_backends.keys()):
        backend = _backends[kind]
        try:
            out.extend(backend.list_records())
        except Exception:
            continue
    return out


def typed_is_enabled(kind: str, key: str) -> bool:
    backend = get_backend(kind)
    if backend is None:
        return False
    return bool(backend.is_enabled(key))


def typed_set_enabled(kind: str, key: str, enabled: bool) -> ModuleRecord:
    backend = get_backend(kind)
    if backend is None:
        raise ValueError("typed_backend_missing:" + kind)
    return backend.set_enabled(key, bool(enabled))


__all__ = [
    "register_typed_backend",
    "unregister_typed_backend",
    "clear_typed_backends",
    "list_typed_backends",
    "parse_typed_name",
    "typed_module_name",
    "get_backend",
    "list_typed_records",
    "typed_is_enabled",
    "typed_set_enabled",
]

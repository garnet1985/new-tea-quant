"""Module conf：defaults.yaml ⊕ userspace/system/config/modules/infra.ai.yaml。"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, FrozenSet

import yaml

_DEFAULTS_PATH = Path(__file__).resolve().parent / "defaults.yaml"
_UI_EXPOSED: FrozenSet[str] = frozenset(
    {"timeout_seconds", "max_tokens", "temperature"}
)


def ui_exposed_keys() -> FrozenSet[str]:
    return _UI_EXPOSED


def coerce_ui_value(key: str, raw: Any) -> Any:
    if key == "timeout_seconds":
        v = float(raw)
        if v <= 0:
            raise ValueError("timeout_seconds must be > 0")
        return v
    if key == "max_tokens":
        v = int(raw)
        if v < 1:
            raise ValueError("max_tokens must be >= 1")
        return v
    if key == "temperature":
        v = float(raw)
        if v < 0 or v > 2:
            raise ValueError("temperature out of range")
        return v
    raise ValueError(f"unknown key {key}")


def _read_mapping(path: Path) -> Dict[str, Any]:
    if not path.is_file():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError(f"invalid conf mapping: {path}")
    return data


def _userspace_override_path() -> Path:
    from core.infra.project_context import ProjectContext

    return ProjectContext.path.get_user_config_root() / "modules" / "infra.ai.yaml"


@lru_cache(maxsize=1)
def defaults() -> Dict[str, Any]:
    base = _read_mapping(_DEFAULTS_PATH)
    try:
        overlay = _read_mapping(_userspace_override_path())
    except Exception:
        overlay = {}
    out = dict(base)
    for key, value in overlay.items():
        if key in _UI_EXPOSED:
            try:
                out[key] = coerce_ui_value(key, value)
            except (TypeError, ValueError):
                continue
        else:
            out[key] = value
    return out


def clear_cache() -> None:
    defaults.cache_clear()

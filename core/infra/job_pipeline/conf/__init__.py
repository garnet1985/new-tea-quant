"""Module conf：defaults.yaml ⊕ userspace/system/config/modules/infra.job_pipeline.yaml。

内部 tunables 不进设置页；需要时改 defaults 或手写 userspace yaml。
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, FrozenSet

import yaml

_DEFAULTS_PATH = Path(__file__).resolve().parent / "defaults.yaml"
_UI_EXPOSED: FrozenSet[str] = frozenset()


def ui_exposed_keys() -> FrozenSet[str]:
    return _UI_EXPOSED


def coerce_ui_value(key: str, raw: Any) -> Any:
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

    return ProjectContext.path.get_user_config_root() / "modules" / "infra.job_pipeline.yaml"


@lru_cache(maxsize=1)
def defaults() -> Dict[str, Any]:
    base = _read_mapping(_DEFAULTS_PATH)
    try:
        overlay = _read_mapping(_userspace_override_path())
    except Exception:
        overlay = {}
    out = dict(base)
    out.update(overlay)
    return out


def clear_cache() -> None:
    defaults.cache_clear()


__all__ = [
    "ui_exposed_keys",
    "coerce_ui_value",
    "defaults",
    "clear_cache",
]

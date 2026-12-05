"""Module default configuration (SSOT: defaults.yaml).

无 PyYAML 时仍须能引导：空 venv 跑 ``install.py`` 会在 resolve_deps 之前
``import ProjectContext``（orchestrator 顶层依赖）。
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Dict

_DEFAULTS_PATH = Path(__file__).resolve().parent / "defaults.yaml"

# 与 defaults.yaml 对齐；无 yaml 时作引导回退。
_FALLBACK: Dict[str, Any] = {
    "duckdb_domains": {
        "data": {"db_path": "data.duckdb"},
        "tag": {"db_path": "tag.duckdb"},
        "strategy": {"db_path": "strategy.duckdb"},
    }
}


@lru_cache(maxsize=1)
def defaults() -> Dict[str, Any]:
    try:
        import yaml
    except ModuleNotFoundError:
        return dict(_FALLBACK)

    with _DEFAULTS_PATH.open(encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if not isinstance(data, dict):
        return dict(_FALLBACK)
    return data

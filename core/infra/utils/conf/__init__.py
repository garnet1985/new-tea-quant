"""Module default configuration (SSOT: defaults.yaml)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Dict

import yaml

_DEFAULTS_PATH = Path(__file__).resolve().parent / "defaults.yaml"


@lru_cache(maxsize=1)
def defaults() -> Dict[str, Any]:
    with _DEFAULTS_PATH.open(encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if not isinstance(data, dict):
        return {}
    return data


def pkg_index_defaults() -> Dict[str, Any]:
    block = defaults().get("pkg_index")
    return block if isinstance(block, dict) else {}
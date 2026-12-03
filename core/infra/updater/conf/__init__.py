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


def request_timeout_sec_default() -> float:
    try:
        value = float(defaults().get("request_timeout_sec", 15))
    except (TypeError, ValueError):
        return 15.0
    return value if value > 0 else 15.0


def zip_download_timeout_sec_default() -> float:
    try:
        value = float(defaults().get("zip_download_timeout_sec", 300))
    except (TypeError, ValueError):
        return 300.0
    return value if value > 0 else 300.0
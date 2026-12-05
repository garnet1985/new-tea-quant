"""Module default configuration (userspace override later)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

_DEFAULTS_PATH = Path(__file__).resolve().parent / "defaults.yaml"


@lru_cache(maxsize=1)
def defaults() -> dict[str, Any]:
    with _DEFAULTS_PATH.open(encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if not isinstance(data, dict):
        return {}
    return data


def statement_timeout_seconds_default() -> int:
    block = defaults().get("connectors") or {}
    try:
        return max(0, int(block.get("statement_timeout_seconds", 300)))
    except (TypeError, ValueError):
        return 300
"""对外通信配置。运行时地址一律走 ``site_target`` 函数。"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Dict

import yaml

from .site_target import (
    DEFAULT_BASE_URL,
    ai_base_url,
    base_url,
    contact_url,
    disclaimer_url,
    docs_url,
    feedback_url,
    is_loopback_base,
    license_url,
    register_url,
    trace_url,
)

_DEFAULTS_PATH = Path(__file__).resolve().parent / "defaults.yaml"


@lru_cache(maxsize=1)
def defaults() -> Dict[str, Any]:
    with _DEFAULTS_PATH.open(encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if not isinstance(data, dict):
        return {}
    return data

__all__ = [
    "DEFAULT_BASE_URL",
    "ai_base_url",
    "base_url",
    "contact_url",
    "defaults",
    "disclaimer_url",
    "docs_url",
    "feedback_url",
    "is_loopback_base",
    "license_url",
    "register_url",
    "trace_url",
]
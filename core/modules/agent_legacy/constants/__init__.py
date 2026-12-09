"""Module constants (fixed values; not user conf)."""

from __future__ import annotations

PRODUCT_PROVIDER_ID = "ntq"
DEV_OWN_DEFAULT_PROVIDER_ID = "deepseek"
OWN_KEYS_ENV = "NTQ_AGENT_OWN_KEYS"
NAVIGATOR_MODE_ENV = "NTQ_AGENT_NAVIGATOR_MODE"
# 调试 Lab：本机 runs.jsonl；默认关（也可用 userspace/system/agent/lab/enabled）
LAB_ENV = "NTQ_AGENT_LAB"
DEFAULT_SESSION_ID = "default"

__all__ = [
    "DEFAULT_SESSION_ID",
    "DEV_OWN_DEFAULT_PROVIDER_ID",
    "LAB_ENV",
    "NAVIGATOR_MODE_ENV",
    "OWN_KEYS_ENV",
    "PRODUCT_PROVIDER_ID",
]
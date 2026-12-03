"""Module constants (fixed values; not user conf)."""

from __future__ import annotations

DEFAULT_BASE_URL = "https://www.new-tea.cn"
MEMBERSHIP_CONFIG_FILENAME = "membership.json"
MEMBERSHIP_BASE_URL_KEY = "base_url"
AI_API_PATH_SUFFIX = "/api/v1/ntq-ai"

__all__ = [
    "AI_API_PATH_SUFFIX",
    "DEFAULT_BASE_URL",
    "MEMBERSHIP_BASE_URL_KEY",
    "MEMBERSHIP_CONFIG_FILENAME",
]
"""Module constants (fixed values; not user conf)."""

from __future__ import annotations

from typing import FrozenSet

MAX_COMPLETION_MESSAGES = 40
MAX_MESSAGE_CHARS = 80_000
USER_AGENT = "NTQ-ai/0.1.0"
COMPLETION_ROLES: FrozenSet[str] = frozenset({"system", "user", "assistant"})

__all__ = [
    "COMPLETION_ROLES",
    "MAX_COMPLETION_MESSAGES",
    "MAX_MESSAGE_CHARS",
    "USER_AGENT",
]
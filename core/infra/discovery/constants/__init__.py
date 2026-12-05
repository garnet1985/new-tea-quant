"""Module constants (fixed values; not user conf)."""

from __future__ import annotations

DEFAULT_SKIP_MODULES: frozenset[str] = frozenset({"__pycache__", "__init__"})

__all__ = ["DEFAULT_SKIP_MODULES"]
"""Module constants (fixed values; not user conf)."""

from __future__ import annotations

import stat
from typing import FrozenSet

MANIFEST_FILENAME = "manifest.json"
MANIFEST_FORMAT_VERSION = 1

ZIP_DIR_MODE = stat.S_IFDIR | 0o755
ZIP_FILE_MODE = stat.S_IFREG | 0o644

RUNTIME_DIR_NAMES: FrozenSet[str] = frozenset(
    {".ntq", "results", "cache", "output", ".cache"}
)
IGNORE_FILE_SUFFIXES: FrozenSet[str] = frozenset({".pyc", ".pyo"})
IGNORE_FILE_NAMES: FrozenSet[str] = frozenset(
    {
        ".DS_Store",
        "Thumbs.db",
    }
)
IGNORE_DIR_NAMES: FrozenSet[str] = frozenset(
    {
        "__pycache__",
        ".pytest_cache",
        ".git",
        "node_modules",
        ".venv",
    }
)

__all__ = [
    "IGNORE_DIR_NAMES",
    "IGNORE_FILE_NAMES",
    "IGNORE_FILE_SUFFIXES",
    "MANIFEST_FILENAME",
    "MANIFEST_FORMAT_VERSION",
    "RUNTIME_DIR_NAMES",
    "ZIP_DIR_MODE",
    "ZIP_FILE_MODE",
]
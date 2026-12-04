"""Filename / directory rules skipped when collecting userspace artifacts."""

from __future__ import annotations

from pathlib import Path

from core.infra.export_import.constants import (
    IGNORE_DIR_NAMES,
    IGNORE_FILE_NAMES,
    IGNORE_FILE_SUFFIXES,
    RUNTIME_DIR_NAMES,
)


class RuntimeExcludes:
    """收集制品时跳过的运行时 / 缓存目录与文件（无业务特判）。"""

    RUNTIME_DIR_NAMES = RUNTIME_DIR_NAMES
    IGNORE_FILE_SUFFIXES = IGNORE_FILE_SUFFIXES
    IGNORE_FILE_NAMES = IGNORE_FILE_NAMES
    IGNORE_DIR_NAMES = IGNORE_DIR_NAMES

    @staticmethod
    def should_skip_dir(_dir_path: Path, name: str) -> bool:
        return (
            name in RuntimeExcludes.IGNORE_DIR_NAMES
            or name in RuntimeExcludes.RUNTIME_DIR_NAMES
        )

    @staticmethod
    def should_skip_file(file_path: Path) -> bool:
        if file_path.name in RuntimeExcludes.IGNORE_FILE_NAMES:
            return True
        if file_path.suffix.lower() in RuntimeExcludes.IGNORE_FILE_SUFFIXES:
            return True
        if file_path.name.endswith(".bak"):
            return True
        return False
"""Shared atomic JSON write + ISO timestamps for pipeline stores."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from core.infra.utils import Utils

# 仅单测覆盖；生产始终走 ProjectContext userspace。
_runtime_dir_override: Optional[Path] = None


def iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def runtime_dir() -> Path:
    if _runtime_dir_override is not None:
        return _runtime_dir_override
    from core.infra.project_context import ProjectContext

    return ProjectContext.path.get_userspace_ntq_directory() / "runtime"


def set_runtime_dir_override(path: Optional[Path]) -> None:
    """覆盖 runtime 目录；传 ``None`` 清除。仅单测经门面调用。"""
    global _runtime_dir_override
    _runtime_dir_override = Path(path) if path is not None else None


def atomic_write_json(path: Path, payload: Dict[str, Any]) -> None:
    Utils.io.atomic_write_json(path, payload)

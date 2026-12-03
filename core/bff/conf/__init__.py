"""Module default configuration (userspace override later)."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from core.infra.project_context import ProjectContext

_DEFAULTS_PATH = Path(__file__).resolve().parent / "defaults.yaml"


@lru_cache(maxsize=1)
def defaults() -> dict[str, Any]:
    with _DEFAULTS_PATH.open(encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if not isinstance(data, dict):
        return {}
    return data


def _resolve_runtime_conf() -> dict[str, Any]:
    base = dict(defaults())
    ui_dev_port = ProjectContext.config.get_ui_dev_port()
    ui_bff_port = ProjectContext.config.get_ui_bff_port()
    base["PORT"] = int(os.getenv("NTQ_BFF_PORT", str(ui_bff_port)))
    host_env = os.getenv("NTQ_BFF_HOST", str(base.get("HOST", "127.0.0.1")))
    base["HOST"] = str(host_env).strip() or "127.0.0.1"
    base["CORS_ALLOW_ORIGINS"] = [
        f"http://localhost:{ui_dev_port}",
        f"http://127.0.0.1:{ui_dev_port}",
        f"http://localhost:{ui_bff_port}",
        f"http://127.0.0.1:{ui_bff_port}",
    ]
    threaded_env = os.environ.get("BFF_THREADED")
    if threaded_env is not None:
        base["THREADED"] = threaded_env.lower() not in ("0", "false", "no")
    return base


conf: dict[str, Any] = _resolve_runtime_conf()

__all__ = ["conf", "defaults"]
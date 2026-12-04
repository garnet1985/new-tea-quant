"""Runtime tunables (SSOT: conf/defaults.yaml)."""

from __future__ import annotations

from core.modules.data_manager.conf import defaults as load_conf_defaults

_BACKUP = load_conf_defaults().get("backup") or {}

DATE_FMT: str = str(_BACKUP.get("date_fmt", "%Y%m%d"))

__all__ = ["DATE_FMT"]
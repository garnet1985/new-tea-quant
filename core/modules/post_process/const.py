"""Post-process adapter 就绪状态（跨模块契约值）。"""

from __future__ import annotations

STATUS_LIVE = "live"
STATUS_DRY_RUN = "dry_run"
STATUS_UNAVAILABLE = "unavailable"

__all__ = ["STATUS_DRY_RUN", "STATUS_LIVE", "STATUS_UNAVAILABLE"]
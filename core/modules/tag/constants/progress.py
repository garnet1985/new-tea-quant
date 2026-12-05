"""Tag 异步 run progress 常量。"""

from __future__ import annotations

PROGRESS_CHANNEL = "tag-run"
TERMINAL_PROGRESS_STATUSES = frozenset({"completed", "failed", "cancelled"})

__all__ = ["PROGRESS_CHANNEL", "TERMINAL_PROGRESS_STATUSES"]
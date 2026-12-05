"""对外常量（跨模块只经此处或 contracts）。"""

from __future__ import annotations

RESERVED_DEPENDENCY_KEYS = frozenset({"latest_completed_trading_date"})

__all__ = ["RESERVED_DEPENDENCY_KEYS"]
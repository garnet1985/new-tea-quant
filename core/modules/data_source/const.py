"""对外常量（跨模块只经此处或 contracts）。"""

from __future__ import annotations

RESERVED_DEPENDENCY_KEYS = frozenset({"latest_completed_trading_date"})

# 一键 / sources_needing_renew：启用时始终纳入，不因 freshness「已跟上」跳过。
# adj rolling 要重拉窗内事件；last_update 新鲜不等于事件齐全。
ONE_CLICK_ALWAYS_RENEW_KEYS = frozenset({"adj_factor_event"})

__all__ = ["RESERVED_DEPENDENCY_KEYS", "ONE_CLICK_ALWAYS_RENEW_KEYS"]
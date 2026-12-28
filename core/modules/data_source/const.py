"""对外常量（跨模块只经此处或 contracts）。"""

from __future__ import annotations

RESERVED_DEPENDENCY_KEYS = frozenset({"latest_completed_trading_date"})

# 一键 / sources_needing_renew：启用时始终纳入，不因 freshness「已跟上」跳过。
# adj rolling 要重拉窗内事件；last_update 新鲜不等于事件齐全。
ONE_CLICK_ALWAYS_RENEW_KEYS = frozenset({"adj_factor_event"})

# 总进度按上次完整更新的耗时加权，单位秒。截图里的大表占大部分。
RENEW_PROGRESS_WEIGHT_SECONDS = {
    "stock_indicators": 702,  # 11分42秒
    "stock_moneyflow": 573,  # 9分33秒
    "stock_klines": 289,  # 4分49秒
    "adj_factor_event": 71,  # 1分11秒
    "corporate_finance": 25,
    "index_weight": 18,
    "stock_list": 6,
    "trade_calendar": 6,
    "index_klines": 2,
}
RENEW_PROGRESS_WEIGHT_DEFAULT = 1


def renew_progress_weight(source_key: str) -> float:
    key = str(source_key or "").strip()
    return float(RENEW_PROGRESS_WEIGHT_SECONDS.get(key, RENEW_PROGRESS_WEIGHT_DEFAULT))


__all__ = [
    "ONE_CLICK_ALWAYS_RENEW_KEYS",
    "RESERVED_DEPENDENCY_KEYS",
    "RENEW_PROGRESS_WEIGHT_DEFAULT",
    "RENEW_PROGRESS_WEIGHT_SECONDS",
    "renew_progress_weight",
]
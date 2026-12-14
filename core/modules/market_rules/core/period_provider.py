#!/usr/bin/env python3
"""默认时段 provider：IPO 无涨跌停窗口（list_date + 开市日）；halt 读停牌表。"""

from __future__ import annotations

import logging
from typing import Any, Optional, Tuple

logger = logging.getLogger(__name__)

from core.modules.market_rules.constants.period_provider import (
    DEFAULT_IPO_OPEN_DAYS,
    HALT_DATA_KEYS,
    IPO_DATA_KEYS,
)


def build_default_period_provider() -> Any:
    """返回 ``(stock_id, date, data_key, tag_id) -> True|False|None``。"""

    def _provider(stock_id: str, date: str, data_key: str, tag_id: str) -> Optional[bool]:
        sid = str(stock_id or "").strip()
        day = str(date or "").strip().replace("-", "").replace("/", "")
        key = str(data_key or "").strip()
        tid = str(tag_id or "").strip()
        if not sid or len(day) != 8 or not day.isdigit():
            return None
        if key in IPO_DATA_KEYS or tid == "ipo_no_limit" or tid.startswith("ipo_no_limit_"):
            return _in_ipo_no_limit_window(sid, day, tid)
        if key in HALT_DATA_KEYS or tid == "trading_halt":
            return _in_halt_period(sid, day)
        return None

    return _provider


def _ipo_window_config(tag_id: str) -> Tuple[str, int, str]:
    """从当前挂载规则读该 IPO 标签的 ``id_pattern``、窗口天数、上市日起点。"""
    pattern = ""
    days = DEFAULT_IPO_OPEN_DAYS
    list_from = ""
    want = str(tag_id or "").strip() or "ipo_no_limit"
    try:
        from core.modules.market_rules.core.services.effective_period import norm_ymd
        from core.modules.market_rules.market_rules import MarketRules

        rules = MarketRules.current()
        for tag in rules.raw_settings.get("risk_tags") or []:
            if not isinstance(tag, dict):
                continue
            if str(tag.get("id") or "").strip() != want:
                continue
            matching = tag.get("matching") if isinstance(tag.get("matching"), dict) else {}
            pat = str(matching.get("id_pattern") or "").strip()
            if pat:
                pattern = pat
            try:
                days = max(int(tag.get("window_open_days") or days), 1)
            except (TypeError, ValueError):
                pass
            list_from = norm_ymd(tag.get("list_date_from"))
            break
    except Exception:
        pass
    return pattern, days, list_from


def _in_ipo_no_limit_window(stock_id: str, day: str, tag_id: str = "") -> bool:
    from core.modules.market_rules.core.services.matching_service import MatchingService

    pattern, window_days, list_from = _ipo_window_config(tag_id)
    if not pattern or not MatchingService.match_stock_id(
        stock_id, {"id_pattern": pattern}
    ):
        return False
    try:
        from core.modules.data_manager import DataManager
        from core.modules.market_rules.market_rules import MarketRules

        row = DataManager(is_verbose=False).stock.list.load_single(stock_id) or {}
        list_date = str(row.get("list_date") or "").strip().replace("-", "")
        if len(list_date) != 8 or not list_date.isdigit():
            return False
        if list_from and list_date < list_from:
            return False
        if day < list_date:
            return False
        cal_market = MarketRules.resolve_calendar_market_id()
        opens = list(
            DataManager(is_verbose=False).calendar.load_open_dates(
                list_date, day, market=cal_market
            )
            or []
        )
        if not opens or day not in opens:
            return False
        # 上市日起第 1..window_days 个开市日（含上市日）
        return opens.index(day) < int(window_days)
    except Exception as exc:
        logger.debug("ipo_no_limit 判定失败 %s %s: %s", stock_id, day, exc)
        return False


def _in_halt_period(stock_id: str, day: str) -> bool:
    """``sys_data_stock_halt_periods``：任一时段覆盖 ``day`` 则 True。

    无表/无行 → False；userspace ``demo_periods`` 仍可在 tradability 侧叠加。
    """
    try:
        from core.modules.data_manager import DataManager
        from core.modules.data_manager.base_tables import BaseTableNames
        from core.tables.stock.stock_halt_periods.halt_period_rules import is_active_on

        model = DataManager(is_verbose=False).get_table(
            BaseTableNames.STOCK_HALT_PERIODS.value
        )
        rows = model.load_by_stock(stock_id) or []
        return any(is_active_on(row, day) for row in rows)
    except Exception as exc:
        logger.debug("halt_periods 判定失败 %s %s: %s", stock_id, day, exc)
        return False


__all__ = ["build_default_period_provider"]

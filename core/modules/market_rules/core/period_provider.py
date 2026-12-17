#!/usr/bin/env python3
"""时段判定：只消费调用方注入的内存快照，不读库。

MarketRules JSON 用 ``match_on: data_period`` + ``data_key`` 声明要什么；
谁在何时停牌 / 是否落在 IPO 无涨跌停窗，由 strategy 一次 load 后
``MarketRules.set_period_provider(...)`` 注入。本模块只提供「怎么判定」。
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from core.modules.market_rules.constants.period_provider import (
    DEFAULT_IPO_OPEN_DAYS,
    HALT_DATA_KEYS,
    IPO_DATA_KEYS,
)

HaltChecker = Callable[[str, str], bool]


def build_period_provider(
    *,
    list_date_by_stock: Optional[Mapping[str, str]] = None,
    open_dates: Optional[Sequence[str]] = None,
    halt_rows_by_stock: Optional[Mapping[str, Sequence[Any]]] = None,
    halt_checker: Optional[HaltChecker] = None,
) -> Any:
    """由已载入快照构造 ``(stock_id, date, data_key, tag_id) -> True|False|None``。

    - ``list_date_by_stock`` / ``open_dates``：IPO 无涨跌停窗（开市日序列须升序）
    - ``halt_checker`` 优先；否则用 ``halt_rows_by_stock`` + ``is_active_on``
    - 缺数据时对应分支返回 ``False``（未知 ≠ 命中）
    """
    list_dates = {
        str(k).strip(): _norm_ymd(v)
        for k, v in dict(list_date_by_stock or {}).items()
        if str(k).strip()
    }
    opens = [_norm_ymd(d) for d in (open_dates or []) if _norm_ymd(d)]
    halt_rows = {
        str(k).strip(): list(v or [])
        for k, v in dict(halt_rows_by_stock or {}).items()
        if str(k).strip()
    }

    def _provider(stock_id: str, date: str, data_key: str, tag_id: str) -> Optional[bool]:
        sid = str(stock_id or "").strip()
        day = _norm_ymd(date)
        key = str(data_key or "").strip()
        tid = str(tag_id or "").strip()
        if not sid or not day:
            return None
        if key in IPO_DATA_KEYS or tid == "ipo_no_limit" or tid.startswith("ipo_no_limit_"):
            return _in_ipo_no_limit_window(
                sid,
                day,
                tid,
                list_date_by_stock=list_dates,
                open_dates=opens,
            )
        if key in HALT_DATA_KEYS or tid == "trading_halt":
            return _in_halt_period(
                sid,
                day,
                halt_rows_by_stock=halt_rows,
                halt_checker=halt_checker,
            )
        return None

    return _provider


def _norm_ymd(raw: Any) -> str:
    day = str(raw or "").strip().replace("-", "").replace("/", "")
    if len(day) != 8 or not day.isdigit():
        return ""
    return day


def _ipo_window_config(tag_id: str) -> Tuple[str, int, str]:
    """从当前挂载规则读该 IPO 标签的 ``id_pattern``、窗口天数、上市日起点。"""
    pattern = ""
    days = DEFAULT_IPO_OPEN_DAYS
    list_from = ""
    want = str(tag_id or "").strip() or "ipo_no_limit"
    try:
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
            list_from = _norm_ymd(tag.get("list_date_from"))
            break
    except Exception:
        pass
    return pattern, days, list_from


def _in_ipo_no_limit_window(
    stock_id: str,
    day: str,
    tag_id: str,
    *,
    list_date_by_stock: Mapping[str, str],
    open_dates: Sequence[str],
) -> bool:
    from core.modules.market_rules.core.services.matching_service import MatchingService

    pattern, window_days, list_from = _ipo_window_config(tag_id)
    if not pattern or not MatchingService.match_stock_id(
        stock_id, {"id_pattern": pattern}
    ):
        return False
    list_date = str(list_date_by_stock.get(stock_id) or "").strip()
    if not list_date:
        return False
    if list_from and list_date < list_from:
        return False
    if day < list_date:
        return False
    # 上市日起的开市日（已注入日历的子集）
    opens = [d for d in open_dates if d >= list_date]
    if not opens or day not in opens:
        return False
    return opens.index(day) < int(window_days)


def _in_halt_period(
    stock_id: str,
    day: str,
    *,
    halt_rows_by_stock: Mapping[str, Sequence[Any]],
    halt_checker: Optional[HaltChecker],
) -> bool:
    if halt_checker is not None:
        try:
            return bool(halt_checker(stock_id, day))
        except Exception:
            return False
    try:
        from core.tables.stock.stock_halt_periods.halt_period_rules import is_active_on

        rows = halt_rows_by_stock.get(stock_id) or []
        return any(is_active_on(row, day) for row in rows)
    except Exception:
        return False


__all__ = ["build_period_provider"]

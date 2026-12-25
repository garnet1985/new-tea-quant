"""
数据源要不要更新。

每个源声明 update_every。上次成功更新的市场日记在 sys_cache_kv。
缓存里还没有时，按现有数据补记一次。
"""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from core.infra.utils import Utils
from core.modules.data_source.core.service.renew_progress import plain_date, sync_market_day

logger = logging.getLogger(__name__)

CACHE_PREFIX = "renew.last_checked."
_CACHE_TABLE = "sys_cache_kv"


def cache_key(source: str) -> str:
    return f"{CACHE_PREFIX}{source}"


def remember_checked(handler: Any) -> None:
    """这次更新成功跑完后，记下检查到的市场日。"""
    context = getattr(handler, "context", None) or {}
    if context.get("is_dry_run"):
        return
    if int(context.get("_bundle_error_count") or 0):
        return
    get_key = getattr(handler, "get_key", None)
    source = str(get_key() or "").strip() if callable(get_key) else ""
    if not source:
        return
    end = str(context.get("latest_completed_trading_date") or "").strip()
    manager = context.get("data_manager")
    if not end:
        end = sync_market_day(manager)
    checked = plain_date(end)
    if len(checked) < 8:
        return
    try:
        _save_checked(manager, source, checked[:8])
    except Exception:
        logger.warning("没能记下 %s 上次更新的日期", source, exc_info=True)


def source_is_due(context: Dict[str, Any], source_key: str) -> bool:
    """上次更新还在声明的步长里，就不用更新。"""
    config = context.get("config")
    data_manager = context.get("data_manager")
    if config is None or data_manager is None or not hasattr(config, "get_update_every"):
        return True
    every = config.get_update_every() or {}
    unit = str(every.get("unit") or "").strip()
    length = int(every.get("length") or 0)
    if not unit or length <= 0:
        return True
    end = str(context.get("latest_completed_trading_date") or "").strip()
    if not end:
        end = sync_market_day(data_manager)
    end = plain_date(end)
    if len(end) < 8:
        return True
    checked = load_or_seed(data_manager, config, source_key, end)
    if not checked:
        return True
    return _behind(checked, end, unit, length)


def load_or_seed(data_manager, config, source_key: str, end_day: str) -> str:
    """读上次更新日。没有记录时按现有数据补一条。"""
    source = str(source_key or "").strip()
    if not source:
        return ""
    stored = _load_checked(data_manager, source)
    if stored:
        return stored
    seeded = _seed_checked(data_manager, config, source, end_day)
    if seeded:
        try:
            _save_checked(data_manager, source, seeded)
        except Exception:
            logger.warning("没能补记 %s 上次更新的日期", source, exc_info=True)
    return seeded


def _behind(checked: str, end_day: str, unit: str, length: int) -> bool:
    checked_day = _as_day(checked)
    if not checked_day:
        return True
    period = Utils.date.normalize_period_type(unit)
    if period == Utils.date.PERIOD_DAY:
        try:
            return Utils.date.diff_days(checked_day, end_day) >= length
        except Exception:
            return checked_day < end_day
    required = _completed_period(end_day, period)
    current = _period_of(checked_day, period)
    if not required or not current:
        return True
    if length <= 1:
        return current < required
    return _period_gap(current, required, period) >= length


def _completed_period(end_day: str, period: str) -> str:
    day = plain_date(end_day)
    if len(day) < 8 or not day[:8].isdigit():
        return ""
    year, month, dom = int(day[:4]), int(day[4:6]), int(day[6:8])
    month_done = dom >= _month_last_day(year, month)
    if period == Utils.date.PERIOD_MONTH:
        if month_done:
            return f"{year:04d}{month:02d}"
        month -= 1
        if month == 0:
            year -= 1
            month = 12
        return f"{year:04d}{month:02d}"
    quarter = (month - 1) // 3 + 1
    if month == quarter * 3 and month_done:
        return f"{year}Q{quarter}"
    quarter -= 1
    if quarter == 0:
        year -= 1
        quarter = 4
    return f"{year}Q{quarter}"


def _period_of(day: str, period: str) -> str:
    if period == Utils.date.PERIOD_MONTH:
        return day[:6]
    if period == Utils.date.PERIOD_QUARTER:
        month = int(day[4:6])
        return f"{day[:4]}Q{(month - 1) // 3 + 1}"
    return day[:8]


def _period_gap(current: str, required: str, period: str) -> int:
    try:
        return int(Utils.date.diff_periods(current, required, period))
    except Exception:
        return 1 if current < required else 0


def _month_last_day(year: int, month: int) -> int:
    if month == 2:
        leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
        return 29 if leap else 28
    if month in (4, 6, 9, 11):
        return 30
    return 31


def _as_day(value: str) -> str:
    raw = plain_date(value)
    if len(raw) >= 8 and raw[:8].isdigit():
        return raw[:8]
    if len(raw) == 6 and raw.isdigit():
        year, month = int(raw[:4]), int(raw[4:6])
        return f"{year:04d}{month:02d}{_month_last_day(year, month):02d}"
    upper = raw.upper()
    if len(upper) == 6 and upper[4] == "Q" and upper[5] in "1234":
        year = int(upper[:4])
        month = int(upper[5]) * 3
        return f"{year:04d}{month:02d}{_month_last_day(year, month):02d}"
    return ""


def _seed_checked(data_manager, config, source: str, end_day: str) -> str:
    table_name = config.get_table_name() if hasattr(config, "get_table_name") else ""
    if not table_name:
        return ""
    try:
        table = data_manager.get_table(table_name)
    except Exception:
        return ""
    if table is None:
        return ""
    date_field = config.get_date_field() if hasattr(config, "get_date_field") else ""
    if source == "adj_factor_event":
        date_field = "event_date"
    if date_field:
        seeded = _as_day(_latest_value(table, date_field))
        if seeded:
            return seeded
    if _schema_has(table, "last_update"):
        day = _as_day(_latest_value(table, "last_update"))
        if day:
            return day
    if source == "trade_calendar":
        return _seed_calendar(table, end_day)
    return ""


def _seed_calendar(table, end_day: str) -> str:
    """日历常写到更远的日期。已经覆盖当前截止日时，按这一天补记。"""
    end = _as_day(end_day)
    if not end:
        return ""
    try:
        from core.modules.market_rules import MarketRules

        covered = table.load_db_latest_completed_trading_date(
            as_of_date=end,
            market=MarketRules.resolve_calendar_market_id(),
        )
    except Exception:
        covered = ""
    covered_day = _as_day(covered)
    if covered_day and covered_day >= end:
        return end
    return covered_day


def _latest_value(table, field: str) -> str:
    if not field or not hasattr(table, "load_one"):
        return ""
    try:
        row = table.load_one("1=1", order_by=f"{field} DESC")
    except Exception:
        return ""
    if not isinstance(row, dict):
        return ""
    return str(row.get(field) or "").strip()


def _schema_has(table, field_name: str) -> bool:
    if table is None or not hasattr(table, "load_schema"):
        return False
    schema = table.load_schema() or {}
    fields = schema.get("fields") or []
    return any(isinstance(field, dict) and field.get("name") == field_name for field in fields)


def _load_checked(data_manager, source: str) -> str:
    model = _cache_model(data_manager)
    if model is None:
        return ""
    try:
        row = model.load_by_key(cache_key(source))
    except Exception:
        logger.debug("读取 %s 上次更新日期失败", source, exc_info=True)
        return ""
    if not isinstance(row, dict):
        return ""
    return _as_day(str(row.get("text") or ""))


def _save_checked(data_manager, source: str, day: str) -> None:
    model = _cache_model(data_manager)
    if model is None:
        raise RuntimeError("没有系统缓存表")
    model.save_by_key(cache_key(source), text=day)


def _cache_model(data_manager):
    if data_manager is None:
        return None
    try:
        return data_manager.get_table(_CACHE_TABLE)
    except Exception:
        return None

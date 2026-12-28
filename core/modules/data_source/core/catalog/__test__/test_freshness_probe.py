"""Tests for UI freshness evaluation."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from core.modules.data_source.core.catalog.freshness_probe import _resolve_freshness_end_date
from core.modules.data_source.core.service import renew_progress
from core.modules.data_source.core.service.date_range.date_range_service import needs_renew_work


class _UnreadyManager:
    _data_service = None
    _initialized = False

    @property
    def service(self):
        raise RuntimeError("DataManager 未初始化，请先调用 initialize()")


def test_freshness_end_date_is_calendar_only(monkeypatch):
    monkeypatch.setattr(renew_progress, "sync_market_day", lambda _dm: "20260115")
    assert _resolve_freshness_end_date(_UnreadyManager()) == "20260115"


def test_freshness_end_date_empty_when_calendar_unavailable(monkeypatch):
    monkeypatch.setattr(renew_progress, "sync_market_day", lambda _dm: "")
    assert _resolve_freshness_end_date(_UnreadyManager()) == ""


def _due(checked: str, *, unit: str, length: int, end: str, source: str) -> bool:
    config = MagicMock()
    config.get_update_every.return_value = {"unit": unit, "length": length}
    context = {
        "config": config,
        "data_manager": MagicMock(),
        "latest_completed_trading_date": end,
    }
    with patch(
        "core.modules.data_source.core.service.renew_check.load_or_seed",
        return_value=checked,
    ):
        return needs_renew_work(context, source_key=source)


def test_daily_source_is_current_on_the_same_market_day():
    assert _due("20261224", unit="day", length=1, end="20261224", source="lpr") is False


def test_daily_source_needs_update_on_the_next_market_day():
    assert _due("20261223", unit="day", length=1, end="20261224", source="lpr") is True


def test_monthly_source_is_current_until_the_next_completed_month():
    assert _due("20261224", unit="month", length=1, end="20261224", source="cpi") is False


def test_monthly_source_needs_update_when_last_check_is_the_previous_month():
    assert _due("20261031", unit="month", length=1, end="20261224", source="cpi") is True


def test_quarterly_source_is_current_until_the_quarter_ends():
    assert _due("20260930", unit="quarter", length=1, end="20261224", source="gdp") is False


def test_missing_last_check_needs_update():
    assert _due("", unit="day", length=1, end="20261224", source="stock_st_periods") is True

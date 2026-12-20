"""CalendarService latest completed 推导与 data.json as-of。"""
from unittest.mock import MagicMock, patch

import pytest

from core.modules.data_manager.core.data_services.calendar.calendar_service import CalendarService

pytestmark = pytest.mark.force_run


@pytest.fixture(autouse=True)
def _calendar_market_sse(monkeypatch: pytest.MonkeyPatch):
    """单测不依赖 ProjectContext；空 market 解析为 SSE。"""
    monkeypatch.setattr(
        "core.modules.data_manager.core.data_services.calendar.calendar_service._resolve_calendar_market",
        lambda market="": str(market or "").strip() or "SSE",
    )


def _service_with_calendar(calendar_model) -> CalendarService:
    dm = MagicMock()
    dm.get_table.return_value = calendar_model
    return CalendarService(dm)


def test_derive_completed_uses_cal_max_when_before_as_of():
    cal = MagicMock()
    cal.load_db_latest_trading_date.return_value = "20250524"
    cal.load_db_latest_completed_trading_date.return_value = "20250520"
    svc = _service_with_calendar(cal)

    assert svc._derive_completed_from_trade_calendar(as_of_date="20250524") == "20250520"
    cal.load_previous_open_date_before.assert_not_called()


def test_derive_completed_pushes_back_when_cal_max_equals_as_of():
    cal = MagicMock()
    cal.load_db_latest_trading_date.return_value = "20250524"
    cal.load_db_latest_completed_trading_date.return_value = "20250524"
    cal.load_previous_open_date_before.return_value = "20250523"
    svc = _service_with_calendar(cal)

    assert svc._derive_completed_from_trade_calendar(as_of_date="20250524") == "20250523"
    cal.load_previous_open_date_before.assert_called_once_with(
        "20250524", market="SSE"
    )


def test_derive_completed_keeps_today_after_session_close(monkeypatch):
    cal = MagicMock()
    cal.load_db_latest_trading_date.return_value = "20250523"
    cal.load_db_latest_completed_trading_date.return_value = "20250523"
    svc = _service_with_calendar(cal)

    monkeypatch.setattr(
        "core.infra.utils.Utils.date.today",
        staticmethod(lambda: "20250523"),
    )
    monkeypatch.setattr(
        CalendarService,
        "_regular_session_closed",
        staticmethod(lambda: True),
    )

    assert svc._derive_completed_from_trade_calendar(as_of_date="20250523") == "20250523"
    cal.load_previous_open_date_before.assert_not_called()


def test_derive_completed_pushes_back_today_before_session_close(monkeypatch):
    cal = MagicMock()
    cal.load_db_latest_trading_date.return_value = "20250523"
    cal.load_db_latest_completed_trading_date.return_value = "20250523"
    cal.load_previous_open_date_before.return_value = "20250522"
    svc = _service_with_calendar(cal)

    monkeypatch.setattr(
        "core.infra.utils.Utils.date.today",
        staticmethod(lambda: "20250523"),
    )
    monkeypatch.setattr(
        CalendarService,
        "_regular_session_closed",
        staticmethod(lambda: False),
    )

    assert svc._derive_completed_from_trade_calendar(as_of_date="20250523") == "20250522"



def test_stale_calendar_does_not_freeze_the_end_date():
    cal = MagicMock()
    cal.load_db_latest_trading_date.return_value = "20261015"
    svc = _service_with_calendar(cal)

    assert svc._derive_completed_from_trade_calendar(as_of_date="20261017") == ""
    cal.load_db_latest_completed_trading_date.assert_not_called()


def test_resolve_prefers_trade_calendar_over_real_world():
    cal = MagicMock()
    cal.load_db_latest_trading_date.return_value = "20250524"
    cal.load_db_latest_completed_trading_date.return_value = "20250520"
    svc = _service_with_calendar(cal)

    with patch.object(
        svc, "get_real_world_latest_completed_trading_date", return_value="20250521"
    ) as rw:
        date, source = svc._resolve_raw_latest_completed(as_of_date="20250524")

    assert date == "20250520"
    assert source == "trade_calendar"
    rw.assert_not_called()


def test_get_latest_completed_uses_data_json_override():
    cal = MagicMock()
    cal.load_db_latest_completed_trading_date.return_value = "20260610"
    svc = _service_with_calendar(cal)

    with patch(
        "core.modules.data_manager.core.data_services.calendar.calendar_service.ProjectContext.config.get_assumed_latest_completed_trading_date",
        return_value="20260101",
    ):
        assert svc.get_latest_completed_trading_date(as_of_date="20260611") == "20260101"


def test_get_latest_completed_falls_back_without_config():
    cal = MagicMock()
    cal.load_db_latest_trading_date.return_value = "20250524"
    cal.load_db_latest_completed_trading_date.return_value = "20250520"
    svc = _service_with_calendar(cal)

    with patch(
        "core.modules.data_manager.core.data_services.calendar.calendar_service.ProjectContext.config.get_assumed_latest_completed_trading_date",
        return_value=None,
    ):
        assert svc.get_latest_completed_trading_date(as_of_date="20250524") == "20250520"


def test_load_open_dates_rebinds_when_cached_model_db_released():
    stale = MagicMock()
    stale.db = None
    stale.load_range.return_value = []

    live_db = MagicMock()
    live_db._initialized = True
    fresh = MagicMock()
    fresh.db = live_db
    fresh.load_range.return_value = [
        {"cal_date": "20230103", "is_open": 1},
        {"cal_date": "20230104", "is_open": 1},
    ]

    dm = MagicMock()
    dm.get_table.return_value = stale
    svc = CalendarService(dm)
    dm.get_table.return_value = fresh

    assert svc.load_open_dates("20230101", "20251231", market="SSE") == [
        "20230103",
        "20230104",
    ]
    fresh.load_range.assert_called_once()
    stale.load_range.assert_not_called()


def test_get_next_trading_date_reads_calendar():
    cal = MagicMock()
    cal.load_next_open_date_after.return_value = "20240103"
    svc = _service_with_calendar(cal)

    assert svc.get_next_trading_date("20240102") == "20240103"
    cal.load_next_open_date_after.assert_called_once_with("20240102", market="SSE")


def test_get_next_trading_date_raises_when_calendar_has_no_later_open_day():
    cal = MagicMock()
    cal.load_next_open_date_after.return_value = ""
    svc = _service_with_calendar(cal)

    with pytest.raises(ValueError, match="没有 20240102 之后的开市日"):
        svc.get_next_trading_date("20240102")


def test_tag_next_trading_date_uses_calendar():
    from core.modules.data_manager.contracts import TagDataService

    dm = MagicMock()
    dm.calendar.get_next_trading_date.return_value = "20240103"
    svc = TagDataService.__new__(TagDataService)
    svc.data_manager = dm

    assert svc.get_next_trading_date("20240102") == "20240103"
    dm.calendar.get_next_trading_date.assert_called_once_with("20240102")


def test_fetch_with_fallback_uses_registered_fetcher():
    cal = MagicMock()
    svc = _service_with_calendar(cal)
    CalendarService.register_real_world_fetcher(lambda: ("20250519", "sina"))
    try:
        date, provider = svc._fetch_with_fallback()
        assert date == "20250519"
        assert provider == "sina"
    finally:
        CalendarService.register_real_world_fetcher(None)


def test_fetch_with_fallback_guesses_without_fetcher():
    cal = MagicMock()
    svc = _service_with_calendar(cal)
    CalendarService.register_real_world_fetcher(None)
    date, provider = svc._fetch_with_fallback()
    assert provider == "guess"
    assert len(date) == 8

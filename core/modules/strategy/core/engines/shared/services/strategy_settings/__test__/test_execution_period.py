"""simulation.execution 日期：接受日期控件的 YYYY-MM-DD，收成 YYYYMMDD。"""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.force_run

from core.modules.strategy.core.engines.shared.services.strategy_settings.strategy_settings import (
    StrategySettings,
)


def _settings(start: str, end: str) -> StrategySettings:
    return StrategySettings(
        raw_settings={
            "is_enabled": True,
            "meta": {"key": "demo"},
            "data": {"base": {"data_key": "stock.kline.daily", "params": {}, "indicators": {}}},
            "goal": {},
            "simulation": {
                "execution": {
                    "mode": "entity_based",
                    "start_date": start,
                    "end_date": end,
                }
            },
        }
    )


def test_dashed_dates_are_stored_as_yyyymmdd() -> None:
    settings = _settings("2026-12-08", "2026-12-29")
    report = settings.validate()
    assert report.is_usable()
    assert settings.start_date == "20261208"
    assert settings.end_date == "20261229"


def test_yyyymmdd_dates_stay_unchanged() -> None:
    settings = _settings("20261208", "20261229")
    report = settings.validate()
    assert report.is_usable()
    assert settings.start_date == "20261208"
    assert settings.end_date == "20261229"


def test_invalid_dashed_date_is_still_rejected() -> None:
    settings = _settings("2026-13-40", "2026-12-29")
    report = settings.validate()
    assert not report.is_usable()
    message = StrategySettings.format_validation_error(report)
    assert "simulation.execution.start_date" in message
    assert "2026-13-40" in message

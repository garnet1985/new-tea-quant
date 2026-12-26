"""data.json settings: simulation keep-N field."""

from __future__ import annotations

import re

import pytest

from core.bff.APIs.platform.app_settings import service as settings_service
from core.bff.APIs.platform.app_settings.service import (
    data_settings_response,
    normalize_positive_int,
)

pytestmark = pytest.mark.force_run


def test_normalize_positive_int():
    from core.bff.APIs.platform.locale_text import t

    assert normalize_positive_int("10", "simulation_results_max_stale_envs") == 10
    with pytest.raises(
        ValueError,
        match=re.escape(
            t("bff.settings.field.gt_zero", field="simulation_results_max_stale_envs")
        ),
    ):
        normalize_positive_int("0", "simulation_results_max_stale_envs")
    with pytest.raises(
        ValueError,
        match=re.escape(
            t(
                "bff.settings.field.positive_int",
                field="simulation_results_max_stale_envs",
            )
        ),
    ):
        normalize_positive_int(None, "simulation_results_max_stale_envs")


def test_data_settings_response_includes_retention(monkeypatch):
    class _Cfg:
        @staticmethod
        def get_simulation_results_max_stale_envs():
            return 5

    class _Path:
        @staticmethod
        def get_data_config_path():
            from pathlib import Path

            return Path("/tmp/userspace/system/config/data/data.json")

    monkeypatch.setattr(
        settings_service,
        "_get_assumed_latest_completed_trading_date",
        lambda: None,
    )
    monkeypatch.setattr(
        settings_service,
        "ProjectContext",
        type("PC", (), {"config": _Cfg, "path": _Path}),
    )
    out = data_settings_response(
        {"default_start_date": "20080101", "default_market_id": "china_a_stock"}
    )
    assert out["simulation_results_max_stale_envs"] == 5
    assert out["default_start_date"] == "20080101"
    assert out["default_market_id"] == "china_a_stock"

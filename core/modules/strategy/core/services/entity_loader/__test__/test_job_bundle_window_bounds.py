"""JobBundleLoader：clock 窗对日频 / 亚日契约的界投影。"""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.force_run

from core.modules.strategy.core.services.entity_loader.job_bundle_loader import (
    JobBundleLoader,
)


def test_window_bounds_project_daily_keep_intraday() -> None:
    s, e = JobBundleLoader._window_bounds_for_data_key(
        "stock.kline.daily", "202501020930", "202501031500"
    )
    assert s == "20250102"
    assert e == "20250103"
    s2, e2 = JobBundleLoader._window_bounds_for_data_key(
        "stock.kline.8h", "202501020930", "202501031500"
    )
    assert s2 == "202501020930"
    assert e2 == "202501031500"

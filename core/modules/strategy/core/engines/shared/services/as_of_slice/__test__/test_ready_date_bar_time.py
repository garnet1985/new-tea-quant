"""ready_date 认 bar_time（亚日契约）。"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

pytestmark = pytest.mark.force_run

from core.modules.strategy.core.engines.shared.services.as_of_slice import AsOfSlice


def test_ready_date_uses_contract_base_time_field() -> None:
    rows = [
        {"bar_time": "202501020930"},
        {"bar_time": "202501021500"},
        {"bar_time": "202501030930"},
        {"bar_time": "202501031500"},
    ]
    contract = SimpleNamespace(
        get_base_time_field=lambda: "bar_time",
        get_entity_data=lambda eid: rows if eid == "x" else [],
    )
    ready = AsOfSlice.ready_date_by_entity(contract, ["x"], min_required=3)
    assert ready["x"] == "202501030930"

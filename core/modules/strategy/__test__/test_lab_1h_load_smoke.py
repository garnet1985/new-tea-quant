"""可选 lab DB smoke：有 sys_data_stock_intraday_klines term=1h 才跑。

演示契约默认可空；本测仅在本地灌了 1h 行时启用。
"""

from __future__ import annotations

import pytest

from core.modules.data_manager import DataManager
from core.modules.data_manager.base_tables import BaseTableNames


def _has_lab_1h() -> bool:
    try:
        model = DataManager().get_table(BaseTableNames.STOCK_INTRADAY_KLINES.value)
        rows = model.load("term = %s", ("1h",), order_by="bar_time ASC", limit=1) or []
        return bool(rows)
    except Exception:
        return False


@pytest.mark.skipif(not _has_lab_1h(), reason="lab 无 stock_intraday_klines/1h（演示默认可空）")
def test_lab_1h_issue_until_asof() -> None:
    from core.modules.data_contract import ContractIssuer
    from core.modules.data_contract.contracts import DATA_KEY
    from core.modules.strategy.core.engines.shared.services.as_of_slice import AsOfSlice
    from core.modules.strategy.core.helpers.run_timeline import resolve_run_timeline

    model = DataManager().get_table(BaseTableNames.STOCK_INTRADAY_KLINES.value)
    sample = model.load("term = %s", ("1h",), order_by="bar_time ASC", limit=1)[0]
    sid = str(sample.get("id") or "").strip()
    start = str(sample.get("bar_time") or "")[:8]
    end = start
    tl = resolve_run_timeline(start, end, bar_interval="1h")
    assert tl.kind == "clock"
    c = ContractIssuer.issue(
        DATA_KEY.STOCK_KLINE_1H,
        entity_ids=[sid],
        runtime={"entity_ids": [sid], "term": "1h", "start": start, "end": end},
        fill_in_data=True,
    )
    rows = (c.get_data() or {}).get(sid) or []
    assert rows, f"expected 1h rows for {sid}"
    point = str(tl.points[0])
    pit = c.until(as_of=point)
    AsOfSlice.base_bar(
        {DATA_KEY.STOCK_KLINE_1H: pit.get(sid) or []},
        base_data_key=DATA_KEY.STOCK_KLINE_1H,
        as_of=point,
        min_required=1,
    )

"""可选 lab DB smoke：有 sys_data_stock_intraday_klines 才跑。"""

from __future__ import annotations

import pytest

pytestmark = pytest.mark.force_run


def _has_lab_8h() -> bool:
    try:
        from core.modules.data_manager import DataManager
        from core.modules.data_manager.base_tables import BaseTableNames

        model = DataManager().get_table(BaseTableNames.STOCK_INTRADAY_KLINES.value)
        if model is None:
            return False
        rows = model.load("term = %s", ("8h",), order_by="bar_time ASC", limit=1) or []
        return bool(rows)
    except Exception:
        return False


@pytest.mark.skipif(not _has_lab_8h(), reason="lab 无 stock_intraday_klines/8h")
def test_lab_8h_issue_until_asof() -> None:
    from core.modules.data_contract import ContractIssuer
    from core.modules.data_contract.contracts import DATA_KEY
    from core.modules.market_rules import MarketRules
    from core.modules.strategy.core.engines.shared.services.as_of_slice import AsOfSlice
    from core.modules.strategy.core.helpers.run_timeline import resolve_run_timeline

    MarketRules.reset()
    MarketRules.mount("china_a_stock")
    ContractIssuer._discovered = False
    ContractIssuer._declarations_cache = {}

    from core.modules.data_manager import DataManager
    from core.modules.data_manager.base_tables import BaseTableNames

    model = DataManager().get_table(BaseTableNames.STOCK_INTRADAY_KLINES.value)
    sample = model.load("term = %s", ("8h",), order_by="bar_time ASC", limit=1)[0]
    sid = str(sample.get("id") or "").strip()
    assert sid

    start, end = "20250102", "20250106"
    tl = resolve_run_timeline(start, end, bar_interval="8h")
    assert tl.kind == "clock"
    assert len(tl.points) >= 2

    c = ContractIssuer.issue(
        DATA_KEY.STOCK_KLINE_8H,
        entity_ids=[sid],
        runtime={"entity_ids": [sid], "term": "8h", "start": start, "end": end},
        fill_in_data=True,
    )
    rows = (c.get_data() or {}).get(sid) or []
    assert rows, f"expected 8h rows for {sid}"

    point = str(tl.points[0])
    pit = c.until(as_of=point)
    bar = AsOfSlice.base_bar(
        {DATA_KEY.STOCK_KLINE_8H: pit.get(sid) or []},
        base_data_key=DATA_KEY.STOCK_KLINE_8H,
        as_of=point,
        min_required=1,
    )
    assert bar is not None
    MarketRules.reset()

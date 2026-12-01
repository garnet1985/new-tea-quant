#!/usr/bin/env python3
"""假港/美 pack 冒烟：mount → 日历键 → 日 K issue。

须先::

    ./venv/bin/python scripts/seed_lab_multi_market_pack.py
    ./venv/bin/python scripts/smoke_multi_market_pack.py
"""

from __future__ import annotations

import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[1]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))


def _check_market(
    *,
    market_id: str,
    calendar_want: str,
    entity_id: str,
    start: str,
    end: str,
) -> None:
    from core.modules.data_contract import ContractIssuer
    from core.modules.data_contract.contracts import DATA_KEY
    from core.modules.market_rules import MarketRules
    from core.modules.strategy.core.helpers.trade_date import load_trade_open_dates

    MarketRules.mount(market_id)
    rules = MarketRules.current()
    cal = rules.calendar_market_id()
    if cal != calendar_want:
        raise SystemExit(f"{market_id}: calendar={cal!r} want {calendar_want!r}")

    opens = load_trade_open_dates(start, end)
    if not opens:
        raise SystemExit(f"{market_id}: no open dates for {calendar_want} in {start}..{end}")

    ContractIssuer._discovered = False
    ContractIssuer._declarations_cache = {}
    c = ContractIssuer.issue(
        DATA_KEY.STOCK_KLINE_DAILY,
        entity_ids=[entity_id],
        runtime={
            "entity_ids": [entity_id],
            "start": start,
            "end": end,
        },
        fill_in_data=True,
    )
    rows = (c.get_data() or {}).get(entity_id) or []
    if not rows:
        raise SystemExit(f"{market_id}: no daily bars for {entity_id}")

    inject = rules.auto_inject_contract_keys()
    print(
        f"OK {market_id}: calendar={cal} opens={len(opens)} "
        f"bars={len(rows)} auto_inject={inject} sample_close={rows[0].get('close')}"
    )


def main() -> int:
    _check_market(
        market_id="hong_kong",
        calendar_want="HKEX",
        entity_id="0700.HK",
        start="20250102",
        end="20250131",
    )
    _check_market(
        market_id="us_stock",
        calendar_want="NYSE",
        entity_id="AAPL.US",
        start="20250102",
        end="20250131",
    )
    # A 股仍应声明 st 注入
    from core.modules.market_rules import MarketRules

    MarketRules.mount("china_a_stock")
    assert "stock.st_periods" in MarketRules.current().auto_inject_contract_keys()
    print("OK china_a_stock auto_inject includes stock.st_periods")
    print("MULTI_MARKET_PACK_SMOKE_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""1h 演示脚手架烟测：建轴 + 装载 stock.kline.1h（表可空）。

用法（仓库根）::

    ./venv/bin/python scripts/smoke_intraday_1h.py
    ./venv/bin/python scripts/smoke_intraday_1h.py --stock 600000.SH --start 20250102 --end 20250103

无行时仍 OK（演示默认可空）；有行时顺带验 until/AsOf。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[1]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--stock", default="600000.SH")
    p.add_argument("--start", default="20250102")
    p.add_argument("--end", default="20250103")
    args = p.parse_args()

    from core.modules.data_contract import ContractIssuer
    from core.modules.data_contract.contracts import DATA_KEY
    from core.modules.market_rules import MarketRules
    from core.modules.strategy.core.engines.shared.services.as_of_slice import AsOfSlice
    from core.modules.strategy.core.helpers.run_timeline import resolve_run_timeline

    MarketRules.mount("china_a_stock")
    ContractIssuer._discovered = False
    ContractIssuer._declarations_cache = {}

    sid = str(args.stock).strip()
    start = str(args.start).strip()
    end = str(args.end).strip()
    tl = resolve_run_timeline(start, end, bar_interval="1h")
    print(f"timeline kind={tl.kind} points={len(tl.points)} interval=1h")

    contract = ContractIssuer.issue(
        DATA_KEY.STOCK_KLINE_1H,
        entity_ids=[sid],
        runtime={"entity_ids": [sid], "term": "1h", "start": start, "end": end},
        fill_in_data=True,
    )
    rows = (contract.get_data() or {}).get(sid) or []
    if not rows:
        print(f"OK (empty): no 1h rows for {sid}; demo scaffold allows empty table")
        return 0
    print(f"loaded {len(rows)} bars for {sid}")

    for point in list(tl.points)[:4]:
        pit = contract.until(as_of=point)
        bar = AsOfSlice.base_bar(
            {DATA_KEY.STOCK_KLINE_1H: pit.get(sid) or []},
            base_data_key=DATA_KEY.STOCK_KLINE_1H,
            as_of=point,
            min_required=1,
        )
        close = None if bar is None else bar.get("close")
        print(f"  as_of={point} n={len(pit.get(sid) or [])} close={close}")

    print("OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

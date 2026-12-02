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


def _issue_daily(entity_id: str, start: str, end: str):
    from core.modules.data_contract import ContractIssuer
    from core.modules.data_contract.contracts import DATA_KEY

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
    return list((c.get_data() or {}).get(entity_id) or [])


def _check_market(
    *,
    market_id: str,
    calendar_want: str,
    entity_id: str,
    start: str,
    end: str,
) -> None:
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

    rows = _issue_daily(entity_id, start, end)
    if not rows:
        raise SystemExit(f"{market_id}: no daily bars for {entity_id}")

    inject = rules.auto_inject_contract_keys()
    print(
        f"OK {market_id}: calendar={cal} opens={len(opens)} "
        f"bars={len(rows)} auto_inject={inject} sample_close={rows[0].get('close')}"
    )


def _check_0700_split_adj() -> None:
    """0700.HK 假 2:1：adj 1→2、raw 腰斩、qfq 跨事件近似连续（统一契约算法）。"""
    from core.modules.market_rules import MarketRules

    MarketRules.mount("hong_kong")
    rows = _issue_daily("0700.HK", "20250102", "20250331")
    if len(rows) < 10:
        raise SystemExit(f"0700 adj: too few bars {len(rows)}")

    split_idx = None
    for i, row in enumerate(rows):
        try:
            f = float(row.get("adj_factor") or 0)
        except (TypeError, ValueError):
            f = 0.0
        if f >= 1.9:
            split_idx = i
            break
    if split_idx is None or split_idx < 1:
        raise SystemExit("0700 adj: missing post-split adj_factor≈2 bars")

    pre = rows[split_idx - 1]
    post = rows[split_idx]
    pre_raw = float((pre.get("raw") or {}).get("close") or 0)
    post_raw = float((post.get("raw") or {}).get("close") or 0)
    pre_qfq = float(pre.get("close") or 0)
    post_qfq = float(post.get("close") or 0)
    pre_adj = float(pre.get("adj_factor") or 0)
    post_adj = float(post.get("adj_factor") or 0)
    if pre_raw <= 0 or post_raw <= 0:
        raise SystemExit("0700 adj: missing raw.close")
    if pre_adj < 0.9 or pre_adj > 1.1:
        raise SystemExit(f"0700 adj: pre adj_factor want ~1 got {pre_adj}")
    if post_adj < 1.9:
        raise SystemExit(f"0700 adj: post adj_factor want ~2 got {post_adj}")
    if not (post_raw < pre_raw * 0.7):
        raise SystemExit(
            f"0700 adj: post raw should ~halve got pre={pre_raw} post={post_raw}"
        )
    # 有 qfq_anchor 时全局 offset 让前复权跨拆股连续（≈300），不必等于 raw/2
    if abs(pre_qfq - post_qfq) > 1.0:
        raise SystemExit(
            f"0700 adj: qfq should be continuous across split "
            f"pre={pre_qfq} post={post_qfq}"
        )
    if not isinstance(pre.get("hfq"), dict) or not isinstance(post.get("hfq"), dict):
        raise SystemExit("0700 adj: missing hfq layer")
    print(
        f"OK 0700.HK adj split@{post.get('date')}: "
        f"adj {pre_adj:.0f}→{post_adj:.0f} raw {pre_raw:.2f}→{post_raw:.2f} "
        f"qfq~{pre_qfq:.2f}/{post_qfq:.2f}"
    )


def _check_aapl_div_adj() -> None:
    """AAPL.US 假派息因子 1→1.05：因子跳变且仍有 raw/hfq。"""
    from core.modules.market_rules import MarketRules

    MarketRules.mount("us_stock")
    rows = _issue_daily("AAPL.US", "20250102", "20250331")
    jump = None
    for i, row in enumerate(rows):
        try:
            f = float(row.get("adj_factor") or 0)
        except (TypeError, ValueError):
            f = 0.0
        if f >= 1.04:
            jump = i
            break
    if jump is None or jump < 1:
        raise SystemExit("AAPL adj: missing post-div adj_factor≈1.05 bars")
    pre = rows[jump - 1]
    post = rows[jump]
    if not isinstance(pre.get("raw"), dict) or not isinstance(post.get("hfq"), dict):
        raise SystemExit("AAPL adj: missing raw/hfq layer")
    pre_adj = float(pre.get("adj_factor") or 0)
    post_adj = float(post.get("adj_factor") or 0)
    if pre_adj < 0.9 or pre_adj > 1.1 or post_adj < 1.04:
        raise SystemExit(f"AAPL adj: factor jump want 1→1.05 got {pre_adj}→{post_adj}")
    print(
        f"OK AAPL.US adj div@{post.get('date')}: "
        f"adj {pre_adj:.2f}→{post_adj:.2f} qfq={float(post.get('close') or 0):.4f}"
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
    _check_0700_split_adj()
    _check_aapl_div_adj()
    # A 股仍应声明 st 注入
    from core.modules.market_rules import MarketRules

    MarketRules.mount("china_a_stock")
    assert "stock.st_periods" in MarketRules.current().auto_inject_contract_keys()
    print("OK china_a_stock auto_inject includes stock.st_periods")
    print("MULTI_MARKET_PACK_SMOKE_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

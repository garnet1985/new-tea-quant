#!/usr/bin/env python3
"""向 lab DuckDB 灌入假港/美 pack（list + calendar + daily kline + adj 事件）。

与 A 股 lab 共存同一库：``.HK`` / ``.US`` 命名空间不撞；日历 ``HKEX`` / ``NYSE``。
复权写入统一表 ``sys_data_adj_factor_events``（与 A 股同 schema；源字段差异只在真 pack 映射）。

用法（仓库根）::

    ./venv/bin/python scripts/seed_lab_multi_market_pack.py
    ./venv/bin/python scripts/seed_lab_multi_market_pack.py --db userspace/system/db/data.duckdb
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Dict, Iterable, List, Sequence

_REPO = Path(__file__).resolve().parents[1]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

DEFAULT_DB = _REPO / "userspace" / "system" / "db" / "data.duckdb"

HK_STOCKS = (
    ("0700.HK", "腾讯控股(假)", 100),
    ("9988.HK", "阿里巴巴(假)", 100),
    ("3690.HK", "美团(假)", 100),
)
US_STOCKS = (
    ("AAPL.US", "Apple(fake)", 1),
    ("MSFT.US", "Microsoft(fake)", 1),
)


def _parse_ymd(s: str) -> date:
    return datetime.strptime(str(s), "%Y%m%d").date()


def _ymd(d: date) -> str:
    return d.strftime("%Y%m%d")


def _daterange(start: date, end: date) -> Iterable[date]:
    cur = start
    while cur <= end:
        yield cur
        cur += timedelta(days=1)


def build_calendar(market: str, start: str, end: str) -> List[Dict[str, object]]:
    """周末休市；假日历，非官方假期表。"""
    rows: List[Dict[str, object]] = []
    for d in _daterange(_parse_ymd(start), _parse_ymd(end)):
        rows.append(
            {
                "market": market,
                "cal_date": _ymd(d),
                "is_open": 0 if d.weekday() >= 5 else 1,
            }
        )
    return rows


def open_dates(market: str, start: str, end: str) -> List[str]:
    return [
        str(r["cal_date"])
        for r in build_calendar(market, start, end)
        if int(r["is_open"]) == 1
    ]


def _ohlc(day_index: int, *, base: float) -> Dict[str, float]:
    close = base + (day_index % 80) * 0.05
    pre = base if day_index == 0 else base + ((day_index - 1) % 80) * 0.05
    return {
        "open": round(close, 4),
        "close": round(close, 4),
        "high": round(close * 1.01, 4),
        "low": round(close * 0.99, 4),
        "pre_close": round(pre, 4),
        "price_change_delta": round(close - pre, 4),
        "price_change_rate_delta": round((close / pre - 1.0) * 100.0, 6) if pre else 0.0,
    }


def seed(
    db_path: Path,
    *,
    start: str,
    end: str,
) -> None:
    import duckdb

    db_path = db_path.resolve()
    if not db_path.is_file():
        raise SystemExit(f"db missing: {db_path}（先 rebuild lab 或建空库）")

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    con = duckdb.connect(str(db_path))
    try:
        # --- calendars ---
        for market in ("HKEX", "NYSE"):
            con.execute(
                "DELETE FROM sys_data_trade_calendar WHERE market = ?", [market]
            )
            cal = build_calendar(market, start, end)
            con.executemany(
                "INSERT INTO sys_data_trade_calendar (market, cal_date, is_open) "
                "VALUES (?, ?, ?)",
                [(r["market"], r["cal_date"], r["is_open"]) for r in cal],
            )
            print(f"  calendar {market}: {len(cal)} rows")

        hk_opens = open_dates("HKEX", start, end)
        us_opens = open_dates("NYSE", start, end)

        # --- list ---
        for sid, name, lot in list(HK_STOCKS) + list(US_STOCKS):
            con.execute("DELETE FROM sys_data_stock_list WHERE id = ?", [sid])
            con.execute(
                """
                INSERT INTO sys_data_stock_list
                  (id, name, list_status, list_date, delist_date, board_lot, last_update)
                VALUES (?, ?, 'L', ?, '', ?, ?)
                """,
                [sid, name, start, int(lot), now],
            )
        print(f"  stock_list: {len(HK_STOCKS) + len(US_STOCKS)} fake names")

        # --- daily klines ---
        # 0700.HK：中段模拟 2:1 拆股（报价腰斩 + factor 1→2，契约 qfq 应连续）
        hk_split = hk_opens[len(hk_opens) // 2] if hk_opens else ""
        # AAPL.US：中段模拟小幅派息累计因子 1→1.05（报价不变）
        us_div = us_opens[len(us_opens) // 2] if us_opens else ""

        def _write_klines(
            stocks: Sequence[tuple],
            dates: Sequence[str],
            *,
            base: float,
            split_date: str = "",
            split_ratio: float = 1.0,
        ) -> int:
            ids = [s[0] for s in stocks]
            if ids:
                placeholders = ",".join(["?"] * len(ids))
                con.execute(
                    f"DELETE FROM sys_data_stock_klines WHERE term = 'daily' "
                    f"AND id IN ({placeholders})",
                    list(ids),
                )
            rows = []
            for sid, _name, _lot in stocks:
                for i, dt in enumerate(dates):
                    px = _ohlc(i, base=base)
                    if (
                        split_date
                        and split_ratio > 1.0
                        and str(dt) >= str(split_date)
                        and sid == stocks[0][0]
                    ):
                        # 仅第一只演示票做拆股报价调整
                        for key in ("open", "close", "high", "low", "pre_close"):
                            px[key] = round(float(px[key]) / split_ratio, 4)
                        px["price_change_delta"] = round(
                            float(px["close"]) - float(px["pre_close"]), 4
                        )
                        pre = float(px["pre_close"]) or 1.0
                        px["price_change_rate_delta"] = round(
                            (float(px["close"]) / pre - 1.0) * 100.0, 6
                        )
                    vol = 50_000 + (i % 40) * 500
                    rows.append(
                        (
                            sid,
                            dt,
                            "daily",
                            px["open"],
                            px["close"],
                            px["high"],
                            px["low"],
                            px["price_change_delta"],
                            px["price_change_rate_delta"],
                            px["pre_close"],
                            vol,
                            round(float(vol) * float(px["close"]), 2),
                        )
                    )
            con.executemany(
                """
                INSERT INTO sys_data_stock_klines
                  (id, date, term, open, close, high, low,
                   price_change_delta, price_change_rate_delta, pre_close, volume, amount)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
            return len(rows)

        n_hk = _write_klines(
            HK_STOCKS, hk_opens, base=300.0, split_date=hk_split, split_ratio=2.0
        )
        n_us = _write_klines(US_STOCKS, us_opens, base=150.0)
        print(f"  klines daily: HK={n_hk} US={n_us} (0700 split@{hk_split or '—'})")

        # --- adj_factor_events（统一表；绝对累计因子，与 A 股契约同算法）---
        fake_ids = [s[0] for s in list(HK_STOCKS) + list(US_STOCKS)]
        if fake_ids:
            ph = ",".join(["?"] * len(fake_ids))
            con.execute(
                f"DELETE FROM sys_data_adj_factor_events WHERE id IN ({ph})",
                fake_ids,
            )

        def _ins_event(
            sid: str,
            event_date: str,
            factor: float,
            *,
            raw_anchor: float,
            qfq_anchor: float,
        ) -> None:
            con.execute(
                """
                INSERT INTO sys_data_adj_factor_events
                  (id, event_date, factor, qfq_anchor, raw_anchor, qfq_diff, last_update)
                VALUES (?, ?, ?, ?, ?, 0, ?)
                """,
                [
                    sid,
                    event_date,
                    float(factor),
                    float(qfq_anchor),
                    float(raw_anchor),
                    now,
                ],
            )

        adj_n = 0
        if hk_opens:
            # 全港假票先挂起点 factor=1；0700 再挂拆股日 factor=2
            for sid, _n, _lot in HK_STOCKS:
                _ins_event(
                    sid,
                    hk_opens[0],
                    1.0,
                    raw_anchor=300.0,
                    qfq_anchor=300.0,
                )
                adj_n += 1
            if hk_split:
                _ins_event(
                    "0700.HK",
                    hk_split,
                    2.0,
                    raw_anchor=150.0,
                    qfq_anchor=300.0,
                )
                adj_n += 1
        if us_opens:
            for sid, _n, _lot in US_STOCKS:
                _ins_event(
                    sid,
                    us_opens[0],
                    1.0,
                    raw_anchor=150.0,
                    qfq_anchor=150.0,
                )
                adj_n += 1
            if us_div:
                _ins_event(
                    "AAPL.US",
                    us_div,
                    1.05,
                    raw_anchor=150.0,
                    qfq_anchor=150.0 / 1.05,
                )
                adj_n += 1
        print(
            f"  adj_factor_events: {adj_n} "
            f"(0700 2:1 @{hk_split or '—'}; AAPL div-factor @{us_div or '—'})"
        )
    finally:
        con.close()
    print(f"OK seeded → {db_path}")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db", type=Path, default=DEFAULT_DB)
    p.add_argument("--start", default="20250101")
    p.add_argument("--end", default="20250331")
    args = p.parse_args()
    seed(args.db, start=str(args.start), end=str(args.end))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

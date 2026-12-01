#!/usr/bin/env python3
"""从现有 data.duckdb 抽 50 股 × 1 年，写入合成 8h K，并替换本地库。

用法（仓库根）::

    ./venv/bin/python scripts/rebuild_intraday_lab_db.py
    ./venv/bin/python scripts/rebuild_intraday_lab_db.py --stock-count 50 --start 20250101 --end 20251231

默认替换 ``userspace/system/db/data.duckdb``（先写 ``.new`` 再原子替换）。
不碰 tag/strategy 库。
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

import duckdb

_REPO = Path(__file__).resolve().parents[1]
_DEFAULT_DB = _REPO / "userspace" / "system" / "db" / "data.duckdb"

# 按 stock 过滤的表：(表名, id 列名)
_STOCK_TABLES = [
    ("sys_data_stock_list", "id"),
    ("sys_data_stock_klines", "id"),
    ("sys_data_stock_indicators", "id"),
    ("sys_data_stock_moneyflow", "id"),
    ("sys_data_adj_factor_events", "id"),
    ("sys_data_corporate_finance", "id"),
    ("sys_data_stock_st_periods", "stock_id"),
    ("sys_data_stock_halt_periods", "stock_id"),
    ("sys_map_stock_area", "stock_id"),
    ("sys_map_stock_board", "stock_id"),
    ("sys_map_stock_market", "stock_id"),
    ("sys_map_sw_stock_industry", "stock_id"),
]

# 整表拷贝（体积小或全局维表）
_COPY_ALL = [
    "sys_data_trade_calendar",
    "sys_data_markets",
    "sys_data_boards",
    "sys_data_areas",
    "sys_data_sw_industry",
    "sys_data_sw_industry_kline",
    "sys_data_gdp",
    "sys_data_cpi",
    "sys_data_ppi",
    "sys_data_pmi",
    "sys_data_lpr",
    "sys_data_shibor",
    "sys_data_money_supply",
    "sys_data_index_list",
    "sys_meta_info",
    "sys_meta_data_renew_progress",
    "sys_cache_kv",
    "cust_data_market_total_mv",
]


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--db", type=Path, default=_DEFAULT_DB, help="目标 data.duckdb 路径")
    p.add_argument("--stock-count", type=int, default=50)
    p.add_argument("--start", default="20250101", help="保留数据起始日 YYYYMMDD")
    p.add_argument("--end", default="20251231", help="保留数据结束日 YYYYMMDD")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument(
        "--keep-old",
        action="store_true",
        help="替换前把旧库挪到 data.duckdb.bak（默认直接删）",
    )
    return p.parse_args()


def _src_has_table(dst: duckdb.DuckDBPyConnection, name: str) -> bool:
    # ATTACH 后 catalog=src、schema=main
    return (
        dst.execute(
            "SELECT 1 FROM information_schema.tables "
            "WHERE table_catalog = 'src' AND table_name = ?",
            [name],
        ).fetchone()
        is not None
    )


def _copy_table_all(dst: duckdb.DuckDBPyConnection, name: str) -> int:
    if not _src_has_table(dst, name):
        print(f"  skip missing {name}")
        return 0
    dst.execute(f'CREATE TABLE "{name}" AS SELECT * FROM src."{name}"')
    n = dst.execute(f'SELECT count(*) FROM "{name}"').fetchone()[0]
    print(f"  copy {name}: {n:,}")
    return int(n)


def _copy_stock_filtered(
    dst: duckdb.DuckDBPyConnection,
    name: str,
    id_col: str,
    *,
    start: str,
    end: str,
) -> int:
    if not _src_has_table(dst, name):
        print(f"  skip missing {name}")
        return 0

    cols = [
        r[0]
        for r in dst.execute(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_catalog = 'src' AND table_name = ? "
            "ORDER BY ordinal_position",
            [name],
        ).fetchall()
    ]

    where = [f'"{id_col}" IN (SELECT id FROM lab_ids)']
    if name == "sys_data_stock_list":
        pass
    elif name in ("sys_data_stock_st_periods", "sys_data_stock_halt_periods"):
        where.append(f"\"start_date\" <= '{end}'")
        if "end_date" in cols:
            where.append(
                f"(\"end_date\" IS NULL OR \"end_date\" = '' OR \"end_date\" >= '{start}')"
            )
    elif name == "sys_data_adj_factor_events" and "event_date" in cols:
        where.append(f"\"event_date\" >= '{start}' AND \"event_date\" <= '{end}'")
    elif "date" in cols:
        where.append(f"\"date\" >= '{start}' AND \"date\" <= '{end}'")

    sql = (
        f'CREATE TABLE "{name}" AS SELECT * FROM src."{name}" WHERE '
        + " AND ".join(where)
    )
    dst.execute(sql)
    n = dst.execute(f'SELECT count(*) FROM "{name}"').fetchone()[0]
    print(f"  filter {name}: {n:,}")
    return int(n)


def _ensure_board_lot(dst: duckdb.DuckDBPyConnection) -> None:
    names = [r[0] for r in dst.execute("DESCRIBE sys_data_stock_list").fetchall()]
    if "board_lot" not in names:
        dst.execute("ALTER TABLE sys_data_stock_list ADD COLUMN board_lot INTEGER")
        print("  + board_lot on sys_data_stock_list")


def _create_intraday_and_seed(dst: duckdb.DuckDBPyConnection) -> int:
    dst.execute(
        """
        CREATE TABLE sys_data_stock_intraday_klines (
            id VARCHAR NOT NULL,
            bar_time VARCHAR NOT NULL,
            term VARCHAR NOT NULL,
            open DOUBLE,
            close DOUBLE,
            high DOUBLE,
            low DOUBLE,
            pre_close DOUBLE,
            volume BIGINT,
            amount DOUBLE,
            PRIMARY KEY (id, term, bar_time)
        )
        """
    )
    # 每个开市日 2 根合成 8h：0930 / 1500，由日 K 拆出；价位与日 K 一致保留 2 位小数
    dst.execute(
        """
        INSERT INTO sys_data_stock_intraday_klines
        SELECT
            id,
            date || '0930' AS bar_time,
            '8h' AS term,
            ROUND(open, 2),
            ROUND(open + (close - open) * 0.45, 2) AS close,
            ROUND(high, 2),
            ROUND(least(open, close, low), 2) AS low,
            ROUND(pre_close, 2),
            CAST(volume * 0.48 AS BIGINT) AS volume,
            ROUND(amount * 0.48, 2) AS amount
        FROM sys_data_stock_klines
        WHERE term = 'daily'
        UNION ALL
        SELECT
            id,
            date || '1500' AS bar_time,
            '8h' AS term,
            ROUND(open + (close - open) * 0.45, 2) AS open,
            ROUND(close, 2),
            ROUND(high, 2),
            ROUND(least(open, close, low), 2) AS low,
            ROUND(pre_close, 2),
            CAST(volume * 0.52 AS BIGINT) AS volume,
            ROUND(amount * 0.52, 2) AS amount
        FROM sys_data_stock_klines
        WHERE term = 'daily'
        """
    )
    n = dst.execute(
        "SELECT count(*) FROM sys_data_stock_intraday_klines WHERE term = '8h'"
    ).fetchone()[0]
    print(f"  seed 8h bars: {n:,}")
    return int(n)


def rebuild(
    db_path: Path,
    *,
    stock_count: int,
    start: str,
    end: str,
    seed: int,
    keep_old: bool,
) -> None:
    db_path = db_path.resolve()
    if not db_path.is_file():
        raise SystemExit(f"source db missing: {db_path}")

    new_path = Path(str(db_path) + ".new")
    if new_path.exists():
        new_path.unlink()
    wal = Path(str(db_path) + ".wal")
    new_wal = Path(str(new_path) + ".wal")
    if new_wal.exists():
        new_wal.unlink()

    print(f"source={db_path}")
    print(f"write={new_path}")
    print(f"stocks={stock_count} window={start}..{end} seed={seed}")

    dst = duckdb.connect(str(new_path))
    try:
        dst.execute(f"ATTACH '{db_path}' AS src (READ_ONLY)")
        # 有日 K 的标的里稳定抽样
        dst.execute(
            f"""
            CREATE TABLE lab_ids AS
            SELECT id FROM (
              SELECT DISTINCT id FROM src.sys_data_stock_klines
              WHERE term = 'daily' AND date >= '{start}' AND date <= '{end}'
              ORDER BY id
            )
            ORDER BY hash(id || '{seed}')
            LIMIT {int(stock_count)}
            """
        )
        ids = [r[0] for r in dst.execute("SELECT id FROM lab_ids ORDER BY id").fetchall()]
        print(f"picked {len(ids)} ids: {ids[:5]}...")

        for name in _COPY_ALL:
            _copy_table_all(dst, name)

        # 指数权重/K 线按年裁一下，避免过大（可选）
        for name, date_col in (
            ("sys_data_index_klines", "date"),
            ("sys_data_index_weight", "date"),
        ):
            if not _src_has_table(dst, name):
                continue
            dst.execute(
                f"""
                CREATE TABLE "{name}" AS
                SELECT * FROM src."{name}"
                WHERE "{date_col}" >= '{start}' AND "{date_col}" <= '{end}'
                """
            )
            n = dst.execute(f'SELECT count(*) FROM "{name}"').fetchone()[0]
            print(f"  trim {name}: {n:,}")

        for name, id_col in _STOCK_TABLES:
            _copy_stock_filtered(dst, name, id_col, start=start, end=end)

        _ensure_board_lot(dst)
        _create_intraday_and_seed(dst)

        # 丢掉辅助表
        dst.execute("DROP TABLE lab_ids")
        dst.execute("DETACH src")
        dst.execute("CHECKPOINT")
    finally:
        dst.close()

    bak = Path(str(db_path) + ".bak")
    if keep_old:
        if bak.exists():
            bak.unlink()
        os.replace(db_path, bak)
        print(f"old -> {bak}")
    else:
        db_path.unlink()
        if wal.exists():
            wal.unlink()
        print(f"deleted {db_path.name}")

    os.replace(new_path, db_path)
    if new_wal.exists():
        new_wal.unlink()
    print(f"installed {db_path}")
    print(f"size={db_path.stat().st_size / (1024**2):.1f} MiB")


def main() -> None:
    args = _parse_args()
    rebuild(
        args.db,
        stock_count=args.stock_count,
        start=args.start,
        end=args.end,
        seed=args.seed,
        keep_old=args.keep_old,
    )


if __name__ == "__main__":
    main()

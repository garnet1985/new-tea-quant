#!/usr/bin/env python3
"""把 lab ``data.duckdb`` 灌进本地 MySQL（默认库 ``ntq-intraday``），方便可视化。

用法（仓库根）::

    ./venv/bin/python scripts/dump_lab_duckdb_to_mysql.py
    ./venv/bin/python scripts/dump_lab_duckdb_to_mysql.py --database ntq-intraday

默认：host=localhost user=root password=空。不改项目 database_type。
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any, List, Sequence, Tuple

import duckdb
import pymysql

_REPO = Path(__file__).resolve().parents[1]
_DEFAULT_DUCK = _REPO / "userspace" / "system" / "db" / "data.duckdb"

# 优先导入的业务表（其余 sys_/cust_ 也会扫）
_PRIORITY = [
    "sys_data_stock_list",
    "sys_data_stock_klines",
    "sys_data_stock_intraday_klines",
    "sys_data_trade_calendar",
    "sys_data_stock_indicators",
    "sys_data_stock_moneyflow",
    "sys_data_adj_factor_events",
    "sys_data_corporate_finance",
    "sys_data_stock_st_periods",
    "sys_data_stock_halt_periods",
]


def _parse() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--duckdb", type=Path, default=_DEFAULT_DUCK)
    p.add_argument("--host", default="localhost")
    p.add_argument("--port", type=int, default=3306)
    p.add_argument("--user", default="root")
    p.add_argument("--password", default="")
    p.add_argument("--database", default="ntq-intraday")
    p.add_argument("--batch", type=int, default=2000)
    return p.parse_args()


def _mysql_type(duck_type: str) -> str:
    t = (duck_type or "").upper()
    if "INT" in t or t in ("BIGINT", "HUGEINT", "UBIGINT"):
        if "BIGINT" in t or "HUGE" in t:
            return "BIGINT"
        return "INT"
    if any(x in t for x in ("DOUBLE", "FLOAT", "REAL", "DECIMAL", "NUMERIC", "HUGEINT")):
        if "DECIMAL" in t:
            return "DECIMAL(18,6)"
        return "DOUBLE"
    if "BOOL" in t:
        return "TINYINT(1)"
    if "DATE" in t and "TIME" not in t:
        return "VARCHAR(16)"
    if "TIMESTAMP" in t or "DATETIME" in t:
        return "DATETIME"
    if "JSON" in t:
        return "JSON"
    # VARCHAR / strings
    if "VARCHAR" in t or "CHAR" in t:
        # duck often VARCHAR without length in describe
        return "VARCHAR(255)"
    return "TEXT"


def _quote_ident(name: str) -> str:
    return "`" + name.replace("`", "``") + "`"


def _list_tables(con: duckdb.DuckDBPyConnection) -> List[str]:
    rows = con.execute("SHOW TABLES").fetchall()
    names = [r[0] for r in rows]
    ordered = [n for n in _PRIORITY if n in names]
    rest = sorted(n for n in names if n not in ordered)
    return ordered + rest


def _describe(con: duckdb.DuckDBPyConnection, table: str) -> List[Tuple[str, str]]:
    # column_name, column_type, null, key, default, extra
    rows = con.execute(f'DESCRIBE "{table}"').fetchall()
    out: List[Tuple[str, str]] = []
    for r in rows:
        out.append((str(r[0]), str(r[1])))
    return out


def _create_table_sql(table: str, cols: Sequence[Tuple[str, str]]) -> str:
    parts = []
    for name, dtype in cols:
        parts.append(f"{_quote_ident(name)} {_mysql_type(dtype)} NULL")
    body = ",\n  ".join(parts)
    return f"CREATE TABLE IF NOT EXISTS {_quote_ident(table)} (\n  {body}\n) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4"


def _insert_table(
    duck: duckdb.DuckDBPyConnection,
    mysql_cur: Any,
    table: str,
    cols: Sequence[Tuple[str, str]],
    *,
    batch: int,
) -> int:
    col_names = [c[0] for c in cols]
    placeholders = ", ".join(["%s"] * len(col_names))
    col_sql = ", ".join(_quote_ident(c) for c in col_names)
    insert_sql = (
        f"INSERT INTO {_quote_ident(table)} ({col_sql}) VALUES ({placeholders})"
    )
    sel = ", ".join(f'"{c}"' for c in col_names)
    rows = duck.execute(f'SELECT {sel} FROM "{table}"').fetchall()
    total = 0
    buf: List[Tuple[Any, ...]] = []
    for row in rows:
        # convert to plain python
        buf.append(tuple(None if v is None else v for v in row))
        if len(buf) >= batch:
            mysql_cur.executemany(insert_sql, buf)
            total += len(buf)
            buf.clear()
    if buf:
        mysql_cur.executemany(insert_sql, buf)
        total += len(buf)
    return total


def main() -> None:
    args = _parse()
    duck_path = args.duckdb.resolve()
    if not duck_path.is_file():
        raise SystemExit(f"duckdb missing: {duck_path}")

    print(f"duckdb={duck_path}")
    print(f"mysql={args.user}@{args.host}:{args.port}/{args.database}")

    conn = pymysql.connect(
        host=args.host,
        port=args.port,
        user=args.user,
        password=args.password,
        charset="utf8mb4",
        autocommit=False,
    )
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"CREATE DATABASE IF NOT EXISTS {_quote_ident(args.database)} "
                "DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
            cur.execute(f"USE {_quote_ident(args.database)}")
        conn.commit()
    finally:
        conn.close()

    conn = pymysql.connect(
        host=args.host,
        port=args.port,
        user=args.user,
        password=args.password,
        database=args.database,
        charset="utf8mb4",
        autocommit=False,
    )
    duck = duckdb.connect(str(duck_path), read_only=True)
    try:
        tables = _list_tables(duck)
        print(f"tables={len(tables)}")
        with conn.cursor() as cur:
            for table in tables:
                cols = _describe(duck, table)
                cur.execute(f"DROP TABLE IF EXISTS {_quote_ident(table)}")
                cur.execute(_create_table_sql(table, cols))
                n = _insert_table(duck, cur, table, cols, batch=args.batch)
                conn.commit()
                print(f"  {table}: {n:,}")
        print("done")
    finally:
        duck.close()
        conn.close()


if __name__ == "__main__":
    main()

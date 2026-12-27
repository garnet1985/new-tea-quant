"""股票列表。"""

from __future__ import annotations

from typing import Any, Dict, List

from core.modules.dashboard.const import MARKET_CODES
from core.modules.dashboard.constants import MARKET_LABELS
from core.modules.data_manager import DataManager
from core.modules.data_manager.contracts import BaseTableNames


def market_code_from_id(stock_id: str) -> str:
    token = str(stock_id or "").strip().upper()
    if "." not in token:
        return ""
    suffix = token.rsplit(".", 1)[-1]
    return suffix if suffix in MARKET_CODES else ""


def market_label(market: str) -> str:
    code = str(market or "").strip().upper()
    return MARKET_LABELS.get(code, "")


def _dict_name_map(dict_table: str, map_table: str, fk: str) -> Dict[str, str]:
    dm = DataManager()
    dictionary = dm.get_table(dict_table)
    maps = dm.get_table(map_table)
    if not dictionary or not maps:
        return {}
    id_to_name = {
        row.get("id"): str(row.get("value") or "").strip()
        for row in (dictionary.load("1=1") or [])
        if row.get("id") is not None
    }
    out: Dict[str, str] = {}
    for row in maps.load("1=1") or []:
        stock_id = str(row.get("stock_id") or "").strip()
        name = id_to_name.get(row.get(fk), "")
        if stock_id and name:
            out[stock_id] = name
    return out


def _area_name_map() -> Dict[str, str]:
    return _dict_name_map(
        BaseTableNames.AREAS.value,
        BaseTableNames.MAP_STOCK_AREA.value,
        "area_id",
    )


def _board_name_map() -> Dict[str, str]:
    return _dict_name_map(
        BaseTableNames.BOARDS.value,
        BaseTableNames.MAP_STOCK_BOARD.value,
        "board_id",
    )


def _daily_cutoff_map() -> Dict[str, str]:
    table = DataManager().get_table(BaseTableNames.STOCK_KLINES.value)
    if not table or not getattr(table, "db", None):
        return {}
    table_name = BaseTableNames.STOCK_KLINES.value
    rows = table.db.execute_sync_query(
        f"SELECT id, MAX(date) AS last_date FROM {table_name} "
        "WHERE term = %s GROUP BY id",
        ("daily",),
    ) or []
    out: Dict[str, str] = {}
    for row in rows:
        stock_id = str(row.get("id") or "").strip()
        last_date = str(row.get("last_date") or "").strip()
        if stock_id and last_date:
            out[stock_id] = last_date
    return out


def _stock_rows(*, include_delisted: bool) -> List[Dict[str, Any]]:
    listing = DataManager().stock.list
    rows = list(listing.load_listed() or [])
    if include_delisted:
        rows.extend(listing.load_delisted() or [])
        rows.sort(key=lambda row: str(row.get("id") or ""))
    return rows


def list_stocks(*, include_delisted: bool = False) -> List[Dict[str, str]]:
    rows = _stock_rows(include_delisted=include_delisted)
    ids = [str(row.get("id") or "").strip() for row in rows if str(row.get("id") or "").strip()]
    industry = DataManager().stock.list.industry_name_map(ids)
    areas = _area_name_map()
    boards = _board_name_map()
    cutoffs = _daily_cutoff_map()
    out: List[Dict[str, str]] = []
    seen = set()
    for row in rows:
        stock_id = str(row.get("id") or "").strip()
        if not stock_id or stock_id in seen:
            continue
        seen.add(stock_id)
        name = str(row.get("name") or "").strip() or stock_id
        market = market_code_from_id(stock_id)
        status = str(row.get("list_status") or "").strip()
        out.append(
            {
                "id": stock_id,
                "name": name,
                "market": market,
                "market_label": market_label(market),
                "industry": str(industry.get(stock_id) or "").strip(),
                "area": str(areas.get(stock_id) or "").strip(),
                "board": str(boards.get(stock_id) or "").strip(),
                "last_date": str(cutoffs.get(stock_id) or "").strip(),
                "list_status": status,
            }
        )
    return out


def find_stock(stock_id: str) -> Dict[str, str] | None:
    sid = str(stock_id or "").strip()
    if not sid:
        return None
    row = DataManager().stock.list.load_single(sid)
    if not row:
        return None
    name = str(row.get("name") or "").strip() or sid
    return {"id": sid, "name": name}

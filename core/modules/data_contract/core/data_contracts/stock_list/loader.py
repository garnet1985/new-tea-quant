"""StockList Loader — 直读 ``sys_data_stock_list``（及维度 map）；不经 ListService。"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Mapping, Optional, Sequence, Union

from core.modules.data_contract.core.base.base_loader import BaseDataContractLoader
from core.modules.data_contract.core.data_contracts._table_io import system_table
from core.modules.data_manager.base_tables import BaseTableNames

logger = logging.getLogger(__name__)

_PIT_DELIST_EMPTY_SQL = (
    "delist_date IS NULL OR delist_date = '' "
    "OR delist_date IN ('0', '0.0')"
)
_PERIOD_WHERE = f"list_date <= %s AND ({_PIT_DELIST_EMPTY_SQL} OR delist_date > %s)"
SURVIVORSHIP_PIT = "pit"
SURVIVORSHIP_SURVIVOR = "survivor"


def _sort_stocks(stocks: List[Dict[str, Any]], order_by: str) -> List[Dict[str, Any]]:
    if order_by:
        try:
            stocks.sort(key=lambda x: x.get(order_by, ""))
        except Exception as e:
            logger.warning("排序失败，使用默认排序: %s", e)
            stocks.sort(key=lambda x: x.get("id", ""))
    return stocks


def _normalize_survivorship(raw: Any) -> str:
    mode = str(raw or SURVIVORSHIP_PIT).strip().lower()
    if mode in (SURVIVORSHIP_PIT, SURVIVORSHIP_SURVIVOR):
        return mode
    return SURVIVORSHIP_PIT


def _period_where_params(
    *,
    period_start: str,
    period_end: str,
    survivorship: Optional[str],
) -> tuple[str, str]:
    mode = _normalize_survivorship(survivorship)
    if mode == SURVIVORSHIP_SURVIVOR:
        return (period_end, period_end)
    return (period_end, period_start)


def _load_stocks_by_ids(
    stock_ids: Sequence[str], order_by: str
) -> List[Dict[str, Any]]:
    ids = [str(s).strip() for s in stock_ids if str(s).strip()]
    if not ids:
        return []
    model = system_table(BaseTableNames.STOCK_LIST.value)
    placeholders = ",".join(["%s"] * len(ids))
    stocks = model.load(
        f"id IN ({placeholders})",
        tuple(ids),
        order_by=f"{order_by} ASC",
    )
    return _sort_stocks(list(stocks or []), order_by)


def _resolve_sw_l1_code(industry: Union[str, int]) -> Optional[str]:
    text = str(industry or "").strip()
    sw = system_table(BaseTableNames.SW_INDUSTRY.value)
    if not text or not sw:
        return None
    if text.endswith(".SI"):
        row = sw.load_one("id = %s AND level = %s", (text, "L1"))
        return text if row else None
    row = sw.load_one("name = %s AND level = %s", (text, "L1"))
    if row and row.get("id"):
        return str(row["id"])
    return None


def _load_by_sw_industry(industry: Union[str, int], order_by: str) -> List[Dict[str, Any]]:
    code = _resolve_sw_l1_code(industry)
    map_model = system_table(BaseTableNames.MAP_SW_STOCK_INDUSTRY.value)
    if not code or not map_model:
        return []
    map_rows = map_model.load("l1_code = %s", (code,)) or []
    stock_ids = [row["stock_id"] for row in map_rows if row.get("stock_id")]
    return _load_stocks_by_ids(stock_ids, order_by)


def _resolve_dim_id(
    dimension: str, value: Union[str, int]
) -> Optional[int]:
    if isinstance(value, int):
        return value
    table = {
        "board": BaseTableNames.BOARDS.value,
        "market": BaseTableNames.MARKETS.value,
        "area": BaseTableNames.AREAS.value,
    }[dimension]
    model = system_table(table)
    if not model:
        return None
    row = model.load_one("value = %s", (value,))
    if row and row.get("id") is not None:
        return int(row["id"])
    if dimension == "market":
        row = model.load_one("code = %s", (value,))
        if row and row.get("id") is not None:
            return int(row["id"])
    return None


def _load_by_dimension(
    dimension: str, value: Union[str, int], order_by: str
) -> List[Dict[str, Any]]:
    map_table = {
        "board": (BaseTableNames.MAP_STOCK_BOARD.value, "board_id"),
        "market": (BaseTableNames.MAP_STOCK_MARKET.value, "market_id"),
        "area": (BaseTableNames.MAP_STOCK_AREA.value, "area_id"),
    }[dimension]
    dim_id = _resolve_dim_id(dimension, value)
    map_model = system_table(map_table[0])
    if dim_id is None or not map_model:
        return []
    map_rows = map_model.load(f"{map_table[1]} = %s", (dim_id,))
    stock_ids = [r["stock_id"] for r in (map_rows or []) if r.get("stock_id")]
    return _load_stocks_by_ids(stock_ids, order_by)


def load_stock_list_rows(
    *,
    stock_id: Optional[str] = None,
    period_start: Optional[str] = None,
    period_end: Optional[str] = None,
    survivorship: Optional[str] = None,
    as_of_date: Optional[str] = None,
    list_status: Optional[Union[str, Sequence[str]]] = None,
    industry: Optional[Union[str, int]] = None,
    board: Optional[Union[str, int]] = None,
    market: Optional[Union[str, int]] = None,
    area: Optional[Union[str, int]] = None,
    order_by: str = "id",
) -> List[Dict[str, Any]]:
    """与旧 ListService.load / load_single 对齐的行加载（契约侧）。"""
    model = system_table(BaseTableNames.STOCK_LIST.value)
    if stock_id is not None:
        row = model.load_by_id(str(stock_id))
        return [row] if row else []

    if period_start is not None or period_end is not None:
        if not period_start or not period_end:
            raise ValueError("period_start 与 period_end 须同时提供")
        if as_of_date:
            raise ValueError("period_* 与 as_of_date 不能同时使用")
        rows = model.load(
            _PERIOD_WHERE,
            _period_where_params(
                period_start=period_start,
                period_end=period_end,
                survivorship=survivorship,
            ),
            order_by=f"{order_by} ASC",
        )
        return _sort_stocks(list(rows or []), order_by)

    if as_of_date:
        rows = model.load(
            _PERIOD_WHERE,
            (as_of_date, as_of_date),
            order_by=f"{order_by} ASC",
        )
        return _sort_stocks(list(rows or []), order_by)

    if industry is not None:
        return _load_by_sw_industry(industry, order_by)
    if board is not None:
        return _load_by_dimension("board", board, order_by)
    if market is not None:
        return _load_by_dimension("market", market, order_by)
    if area is not None:
        return _load_by_dimension("area", area, order_by)

    if list_status is not None:
        statuses = (
            [list_status]
            if isinstance(list_status, str)
            else [str(s) for s in list_status if s]
        )
        if not statuses:
            return []
        placeholders = ",".join(["%s"] * len(statuses))
        rows = model.load(
            f"list_status IN ({placeholders})",
            tuple(statuses),
            order_by=f"{order_by} ASC",
        )
        return _sort_stocks(list(rows or []), order_by)

    return _sort_stocks(list(model.load_all_stocks() or []), order_by)


class StockListLoader(BaseDataContractLoader):
    """Loader for stock list; 直读表 + 维度 map。"""

    def load(self, params: Mapping[str, Any]) -> Any:
        order_by = str(params.get("order_by", "id"))
        stock_id = params.get("stock_id")
        return load_stock_list_rows(
            stock_id=str(stock_id) if stock_id is not None else None,
            period_start=params.get("period_start"),
            period_end=params.get("period_end"),
            survivorship=params.get("survivorship"),
            as_of_date=params.get("as_of_date") or params.get("trade_date"),
            list_status=params.get("list_status"),
            industry=params.get("industry"),
            board=params.get("board"),
            market=params.get("market"),
            area=params.get("area"),
            order_by=order_by,
        )

    def load_batch(
        self,
        entity_ids: Sequence[str],
        params: Mapping[str, Any],
    ) -> Mapping[str, Any]:
        data = self.load(params)
        return {str(eid).strip(): data for eid in entity_ids if str(eid).strip()}

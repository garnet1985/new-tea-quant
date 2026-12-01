"""StockIntradayKline Declaration（``stock.kline.8h``）。"""

from __future__ import annotations

from typing import Any, Dict

from ..data_keys import SYS_DATA_KEY
from .contract import StockIntradayKlineContract
from .issued import StockIntradayKlineIssued


STOCK_KLINE_8H_DECLARATION: Dict[str, Any] = {
    "meta": {
        "key": SYS_DATA_KEY.STOCK_KLINE_8H,
        "type": "time_series",
        "scope": "per_entity",
        "list_data_key": SYS_DATA_KEY.STOCK_LIST,
        "display_name": "股票 8 小时 K 线",
        "description": (
            "sys_data_stock_intraday_klines term=8h；bar_time 轴；"
            "出口 identity raw/hfq（adj_factor=1）与日 K 同形"
        ),
        "unique_keys": ["bar_time"],
        "entity_keys": ["id"],
        "base_time_field": "bar_time",
        "contract": StockIntradayKlineContract,
        "issued_class": StockIntradayKlineIssued,
    },
    "specific": {"default_term": "8h"},
}


__all__ = ["STOCK_KLINE_8H_DECLARATION"]

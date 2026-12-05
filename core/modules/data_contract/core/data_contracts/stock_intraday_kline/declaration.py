"""StockIntradayKline Declaration（``stock.kline.1h`` 演示脚手架）。

框架提供空表 + 契约形状；**默认无行**。用户可复制改 key/表名，或往本表灌
``term=1h``。不是内置真实行情。
"""

from __future__ import annotations

from typing import Any, Dict

from core.infra.locale import loc

from ..data_keys import SYS_DATA_KEY
from .contract import StockIntradayKlineContract
from .issued import StockIntradayKlineIssued


STOCK_KLINE_1H_DECLARATION: Dict[str, Any] = {
    "meta": {
        "key": SYS_DATA_KEY.STOCK_KLINE_1H,
        "type": "time_series",
        "scope": "per_entity",
        "list_data_key": SYS_DATA_KEY.STOCK_LIST,
        "display_name": loc(
            zh_hans="股票 1 小时 K 线（演示）",
            en="Stock 1-hour K-line (demo)",
            default="zh_hans",
        ),
        "description": loc(
            zh_hans=(
                "演示用：sys_data_stock_intraday_klines term=1h；bar_time 轴；"
                "默认无数据；出口 identity raw/hfq（adj_factor=1）与日 K 同形"
            ),
            en=(
                "Demo: sys_data_stock_intraday_klines term=1h; bar_time axis; "
                "no data by default; export identity raw/hfq (adj_factor=1), same shape as daily K"
            ),
            default="zh_hans",
        ),
        "unique_keys": ["bar_time"],
        "entity_keys": ["id"],
        "base_time_field": "bar_time",
        "contract": StockIntradayKlineContract,
        "issued_class": StockIntradayKlineIssued,
    },
    "specific": {"default_term": "1h"},
}


__all__ = ["STOCK_KLINE_1H_DECLARATION"]

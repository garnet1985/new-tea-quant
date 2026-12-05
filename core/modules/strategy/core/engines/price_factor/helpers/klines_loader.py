"""价格回测：按需加载单股 K 线。

本文件:
- load_stock_klines: 经 ``data_key``（通常为 settings.data.base）发契约取行
  边界: 负责 K 线 IO；不负责 slippage 或成交回放
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List

from core.modules.data_contract.contracts import DATA_KEY
from core.modules.strategy.core.helpers.kline_contract import load_kline_rows

logger = logging.getLogger(__name__)


def load_stock_klines(
    stock_id: str,
    *,
    start_date: str,
    end_date: str,
    data_key: str = "",
) -> List[Dict[str, Any]]:
    """经 ContractIssuer 拉 K 线；``data_key`` 缺省日 K。失败返回空列表。"""
    sid = str(stock_id or "").strip()
    start = str(start_date or "").strip()
    end = str(end_date or "").strip()
    if not sid or not start or not end:
        return []
    key = str(data_key or "").strip() or DATA_KEY.STOCK_KLINE_DAILY
    rows = load_kline_rows(sid, data_key=key, start=start, end=end)
    if not rows:
        logger.debug(
            "load_stock_klines 空结果: stock_id=%s %s..%s data_key=%s",
            sid,
            start,
            end,
            key,
        )
    return rows


__all__ = ["load_stock_klines"]

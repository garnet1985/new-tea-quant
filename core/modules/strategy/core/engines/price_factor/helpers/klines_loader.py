"""价格回测：按需加载单股 K 线（日 / 8h）。

本文件:
- load_stock_klines: 经 data_contract ``stock.kline.*`` 取行
  边界: 负责 K 线 IO；不负责 slippage 或成交回放
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List

from core.modules.strategy.core.helpers.kline_contract import load_kline_rows

logger = logging.getLogger(__name__)


def load_stock_klines(
    stock_id: str,
    *,
    start_date: str,
    end_date: str,
    term: str = "daily",
) -> List[Dict[str, Any]]:
    """经 ContractIssuer 拉 K 线；失败返回空列表。"""
    sid = str(stock_id or "").strip()
    start = str(start_date or "").strip()
    end = str(end_date or "").strip()
    if not sid or not start or not end:
        return []
    rows = load_kline_rows(sid, start=start, end=end, term=term)
    if not rows:
        logger.debug(
            "load_stock_klines 空结果: stock_id=%s %s..%s term=%s",
            sid,
            start,
            end,
            term,
        )
    return rows


__all__ = ["load_stock_klines"]

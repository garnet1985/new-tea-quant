"""Dashboard Facade。"""

from __future__ import annotations

from typing import Any, Dict, List, Sequence

from core.modules.dashboard.const import MAX_INDICATORS
from core.modules.dashboard.core.daily_metrics import list_daily_metrics
from core.modules.dashboard.core.finance import (
    chart_finance_events,
    finance_field_catalog,
    list_reports,
)
from core.modules.dashboard.core.indicators import (
    compute_indicator_series,
    indicator_catalog,
    normalize_indicator_keys,
)
from core.modules.dashboard.core.klines import (
    data_key_for_term,
    load_kline_rows,
    to_candle,
)
from core.modules.dashboard.core.periods import list_periods
from core.modules.dashboard.core.stocks import find_stock, list_stocks as load_stock_list


class Dashboard:
    """股票数据看板门面。"""

    MAX_INDICATORS = MAX_INDICATORS

    @staticmethod
    def list_stocks(include_delisted: bool = False) -> List[Dict[str, str]]:
        """股票列表。默认只含在市；``include_delisted`` 为真时加上已退市。"""
        return load_stock_list(include_delisted=bool(include_delisted))

    @staticmethod
    def indicator_catalog() -> List[Dict[str, str]]:
        return indicator_catalog()

    @staticmethod
    def list_periods(stock_id: str) -> List[Dict[str, str]]:
        stock = find_stock(stock_id)
        if stock is None:
            raise ValueError(f"未找到股票: {stock_id}")
        return list_periods(stock["id"])

    @staticmethod
    def load_chart(
        stock_id: str,
        term: str = "daily",
        indicators: Sequence[Any] | None = None,
    ) -> Dict[str, Any]:
        stock = find_stock(stock_id)
        if stock is None:
            raise ValueError(f"未找到股票: {stock_id}")
        periods = list_periods(stock["id"])
        wanted = str(term or "daily").strip() or "daily"
        period = next((row for row in periods if row["term"] == wanted), None)
        if period is None:
            raise ValueError(f"没有这个周期: {wanted}")
        keys = normalize_indicator_keys(indicators)
        rows = load_kline_rows(stock["id"], period["data_key"] or data_key_for_term(wanted))
        candles = [candle for row in rows if (candle := to_candle(row)) is not None]
        reports = list_reports(stock["id"])
        return {
            "stock_id": stock["id"],
            "name": stock["name"],
            "term": period["term"],
            "data_key": period["data_key"],
            "periods": periods,
            "indicators": keys,
            "candles": candles,
            "indicator_series": compute_indicator_series(rows, keys),
            "finance_events": chart_finance_events(reports),
            "daily_metrics": list_daily_metrics(stock["id"]),
        }

    @staticmethod
    def load_finance(stock_id: str) -> Dict[str, Any]:
        stock = find_stock(stock_id)
        if stock is None:
            raise ValueError(f"未找到股票: {stock_id}")
        return {
            "stock_id": stock["id"],
            "name": stock["name"],
            "fields": finance_field_catalog(),
            "reports": list_reports(stock["id"]),
        }

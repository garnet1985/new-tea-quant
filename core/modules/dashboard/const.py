"""数据看板公开常量。"""

from __future__ import annotations

MAX_INDICATORS = 5

ALWAYS_TERMS = ("daily", "weekly", "monthly")

STOCK_KLINE_PREFIX = "stock.kline."

STOCK_FINANCE_KEY = "stock.finance.quarterly"

STOCK_INDICATORS_DAILY_KEY = "stock.indicators.daily"

INDICATOR_KEYS = (
    "ma",
    "ema",
    "boll",
    "macd",
    "rsi",
    "kdj",
    "atr",
    "obv",
)

MARKET_CODES = ("SH", "SZ", "BJ")

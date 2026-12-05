"""pandas-ta 路由：close 序列 vs OHLCV 宽表。"""

from __future__ import annotations

CLOSE_SERIES_INDICATORS = frozenset(
    {"sma", "ema", "wma", "rma", "roc", "mom", "hma", "zlma", "rsi"}
)

OHLCV_DIRECT_INDICATORS = frozenset(
    {
        "cci",
        "willr",
        "mfi",
        "supertrend",
        "vwma",
        "cmf",
        "ad",
        "adosc",
        "ppo",
        "kc",
        "donchian",
        "natr",
        "psar",
        "stochrsi",
        "uo",
        "cmo",
        "aroon",
        "vortex",
        "true_range",
        "trix",
        "kst",
        "efi",
        "pvt",
        "eom",
    }
)

__all__ = ["CLOSE_SERIES_INDICATORS", "OHLCV_DIRECT_INDICATORS"]
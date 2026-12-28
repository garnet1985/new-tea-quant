"""看板指标目录与默认参数。"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

# key -> (中文名, Indicator.compute_batch 配置)
INDICATOR_CATALOG: Dict[str, Tuple[str, Dict[str, List[Dict[str, Any]]]]] = {
    "ma": (
        "MA",
        {
            "sma": [
                {"length": 5, "alias": "ma5"},
                {"length": 10, "alias": "ma10"},
                {"length": 20, "alias": "ma20"},
                {"length": 60, "alias": "ma60"},
            ]
        },
    ),
    "ema": (
        "EMA",
        {
            "ema": [
                {"length": 12, "alias": "ema12"},
                {"length": 26, "alias": "ema26"},
            ]
        },
    ),
    "boll": ("BOLL", {"bbands": [{"length": 20, "std": 2.0, "alias": "boll"}]}),
    "macd": ("MACD", {"macd": [{"fast": 12, "slow": 26, "signal": 9, "alias": "macd"}]}),
    "rsi": ("RSI", {"rsi": [{"length": 14, "alias": "rsi14"}]}),
    "kdj": ("KDJ", {"stoch": [{"k": 9, "d": 3, "smooth_k": 3, "alias": "kdj"}]}),
    "atr": ("ATR", {"atr": [{"length": 14, "alias": "atr14"}]}),
    "obv": ("OBV", {"obv": [{"alias": "obv"}]}),
}

MARKET_LABELS = {
    "SH": "沪市",
    "SZ": "深市",
    "BJ": "北交所",
}

TERM_LABELS = {
    "daily": "日K",
    "weekly": "周K",
    "monthly": "月K",
    "1h": "1小时",
}

# key, 中文名, 单位, 分组
# 单位：per_share / pct / ratio / money / number
# 分组：per_share / profitability / growth / earnings / leverage
FINANCE_FIELDS = (
    ("eps", "每股收益", "per_share", "per_share"),
    ("dt_eps", "稀释每股收益", "per_share", "per_share"),
    ("bps", "每股净资产", "per_share", "per_share"),
    ("ocfps", "每股经营现金流净额", "per_share", "per_share"),
    ("roe", "净资产收益率", "pct", "profitability"),
    ("roe_dt", "扣非净资产收益率", "pct", "profitability"),
    ("roa", "总资产收益率", "pct", "profitability"),
    ("roic", "投入资本回报率", "pct", "profitability"),
    ("netprofit_margin", "销售净利率", "pct", "profitability"),
    ("gross_profit_margin", "毛利率", "pct", "profitability"),
    ("dtprofit_to_profit", "扣非净利/净利润", "ratio", "profitability"),
    ("or_yoy", "营业收入同比", "pct", "growth"),
    ("tr_yoy", "营业总收入同比", "pct", "growth"),
    ("netprofit_yoy", "净利润同比", "pct", "growth"),
    ("basic_eps_yoy", "每股收益同比", "pct", "growth"),
    ("dt_eps_yoy", "稀释每股收益同比", "pct", "growth"),
    ("op_income", "经营活动净收益", "money", "earnings"),
    ("profit_dedt", "扣非净利润", "money", "earnings"),
    ("ebit", "息税前利润", "money", "earnings"),
    ("ebitda", "息税折旧摊销前利润", "money", "earnings"),
    ("fcff", "企业自由现金流量", "money", "earnings"),
    ("fcfe", "股东自由现金流量", "money", "earnings"),
    ("netdebt", "净债务", "money", "leverage"),
    ("interestdebt", "带息债务", "money", "leverage"),
    ("debt_to_assets", "资产负债率", "pct", "leverage"),
    ("debt_to_eqt", "产权比率", "ratio", "leverage"),
    ("assets_to_eqt", "权益乘数", "ratio", "leverage"),
    ("current_ratio", "流动比率", "ratio", "leverage"),
    ("quick_ratio", "速动比率", "ratio", "leverage"),
    ("ar_turn", "应收账款周转率", "ratio", "leverage"),
)

# K 线悬停里写出的核心财报字段，与财报摘要头条一致
CHART_FINANCE_KEYS = ("eps", "roe", "netprofit_yoy", "debt_to_assets")

# K 线悬停里写出的日频基本面字段
DAILY_METRIC_FIELDS = (
    "pe_ttm",
    "pb",
    "turnover_rate",
    "volume_ratio",
    "total_market_value",
)

LINE_COLORS = (
    "#64B5F6",
    "#BA68C8",
    "#4DD0E1",
    "#AED581",
    "#FF8A65",
    "#F06292",
)

"""跨模块公开常量。"""

from __future__ import annotations

ALIAS_KEY = "alias"

# 与行情 / 元数据冲突的保留名（勿当指标字段）
RESERVED_FIELD_NAMES = frozenset(
    {
        "date",
        "open",
        "high",
        "low",
        "close",
        "volume",
        "amount",
        "turnover",
        "turnover_rate",
        "turnover_value",
        "pre_close",
        "preclose",
        "change",
        "pct_chg",
        "pct_change",
        "factor",
        "adj_factor",
        "hfq_factor",
        "qfq_factor",
        "code",
        "ts_code",
        "symbol",
        "name",
        "entity_id",
        "stock_id",
    }
)

__all__ = ["ALIAS_KEY", "RESERVED_FIELD_NAMES"]
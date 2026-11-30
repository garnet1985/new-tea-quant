#!/usr/bin/env python3
"""商品期货市场规则（Commodity Future Market Rules）。"""

from typing import Any, Dict

from ...base.market_base_rules import MarketBaseRules


class CommodityFutureRules(MarketBaseRules):
    """商品期货：涨跌幅与整手由 settings / rules 条目驱动基类。"""

    @property
    def profile_id(self) -> str:
        return "commodity_future"

    @property
    def settings(self) -> Dict[str, Any]:
        from .settings import settings as settings_dict
        return settings_dict


__all__ = ["CommodityFutureRules"]

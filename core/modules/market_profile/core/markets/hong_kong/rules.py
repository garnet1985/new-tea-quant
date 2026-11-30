#!/usr/bin/env python3
"""港股市场规则（Hong Kong Market Rules）。"""

from typing import Any, Dict

from ...base.market_base_rules import MarketBaseRules


class HongKongRules(MarketBaseRules):
    """港股市场规则。无涨跌幅由 settings ``default_ratio: 0`` 走基类恒 True。"""

    @property
    def profile_id(self) -> str:
        return "hong_kong"

    @property
    def settings(self) -> Dict[str, Any]:
        from .settings import settings as settings_dict
        return settings_dict


__all__ = ["HongKongRules"]

#!/usr/bin/env python3
"""外汇市场规则（Forex Market Rules）。"""

from typing import Any, Dict

from ...base.market_base_rules import MarketBaseRules


class ForexRules(MarketBaseRules):
    """外汇：无涨跌幅；标准手由 settings ``default_min_lot`` / ``lot_step`` 驱动。"""

    @property
    def profile_id(self) -> str:
        return "forex"

    @property
    def settings(self) -> Dict[str, Any]:
        from .settings import settings as settings_dict
        return settings_dict


__all__ = ["ForexRules"]

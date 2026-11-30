#!/usr/bin/env python3
"""美股市场规则（US Stock Market Rules）。"""

from typing import Any, Dict

from ...base.market_base_rules import MarketBaseRules


class USStockRules(MarketBaseRules):
    """美股：无涨跌幅 + 1 股起，均由 settings 驱动基类默认实现。"""

    @property
    def profile_id(self) -> str:
        return "us_stock"

    @property
    def settings(self) -> Dict[str, Any]:
        from .settings import settings as settings_dict
        return settings_dict


__all__ = ["USStockRules"]

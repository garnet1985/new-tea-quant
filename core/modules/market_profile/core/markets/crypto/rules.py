#!/usr/bin/env python3
"""数字货币市场规则（Crypto Market Rules）。"""

from typing import Any, Dict

from ...base.market_base_rules import MarketBaseRules


class CryptoRules(MarketBaseRules):
    """数字货币：无涨跌幅 + 1 单位起，均由 settings 驱动基类。"""

    @property
    def profile_id(self) -> str:
        return "crypto"

    @property
    def settings(self) -> Dict[str, Any]:
        from .settings import settings as settings_dict
        return settings_dict


__all__ = ["CryptoRules"]

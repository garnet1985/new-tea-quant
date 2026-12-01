#!/usr/bin/env python3
"""卖出限制（T+N 交易门闸），非清算所交收周期。"""


class SettlementService:
    """卖出限制计算（历史类名；语义为 sell_restriction）。"""

    @staticmethod
    def is_allowed_to_sell(days_held: int, t_plus: int) -> bool:
        """持有开市日数 ``days_held`` 是否已满足 T+N 卖出限制。"""
        return int(days_held) >= int(t_plus)


__all__ = ["SettlementService"]

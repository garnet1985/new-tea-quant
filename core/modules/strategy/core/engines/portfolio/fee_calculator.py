"""Portfolio 成交费用计算。

本文件:
- FeeCalculator: 佣金 / 印花税 / 过户费；buy_total_cost / sell_net_proceeds
  边界: 负责费率数学；**市场费率 SSOT 仅在 market_rules**（``costs.fee_components``）
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Literal, Optional, Sequence


@dataclass(frozen=True)
class FeeCalculator:
    """成交费用：佣金 + 过户费；卖出另加印花税。"""

    commission_rate: float = 0.0
    min_commission: float = 0.0
    stamp_duty_rate: float = 0.0
    transfer_fee_rate: float = 0.0

    @classmethod
    def from_mounted_market_rules(cls) -> "FeeCalculator":
        """从已 mount 的 ``MarketRules.current().fee_components()`` 构建（生产主路径）。"""
        from core.modules.market_rules import MarketRules

        return cls.from_fee_components(MarketRules.current().fee_components())

    @classmethod
    def from_fee_components(cls, components: Sequence[Dict[str, Any]]) -> "FeeCalculator":
        """由 MR ``fee_components`` 列表解析数值。"""
        commission_rate = 0.0
        min_commission = 0.0
        stamp_duty_rate = 0.0
        transfer_fee_rate = 0.0
        for c in components or []:
            if not isinstance(c, dict):
                continue
            key = str(c.get("key") or "").strip()
            rate = float(c.get("rate") or 0.0)
            if key == "commission":
                commission_rate = rate
                if c.get("min_amount") is not None:
                    min_commission = float(c.get("min_amount") or 0.0)
            elif key == "stamp_duty":
                stamp_duty_rate = rate
            elif key in {"transfer_fee", "transfer"}:
                transfer_fee_rate = rate
        return cls(
            commission_rate=commission_rate,
            min_commission=min_commission,
            stamp_duty_rate=stamp_duty_rate,
            transfer_fee_rate=transfer_fee_rate,
        )

    @classmethod
    def from_rates(
        cls,
        *,
        commission_rate: float = 0.0,
        min_commission: float = 0.0,
        stamp_duty_rate: float = 0.0,
        transfer_fee_rate: float = 0.0,
    ) -> "FeeCalculator":
        """测试 / 显式数值注入；生产请 ``from_mounted_market_rules``。"""
        return cls(
            commission_rate=float(commission_rate or 0.0),
            min_commission=float(min_commission or 0.0),
            stamp_duty_rate=float(stamp_duty_rate or 0.0),
            transfer_fee_rate=float(transfer_fee_rate or 0.0),
        )

    def calculate_fees(self, amount: float, side: Literal["buy", "sell"]) -> float:
        amt = max(float(amount or 0.0), 0.0)
        commission = max(amt * self.commission_rate, self.min_commission)
        fees = commission + amt * self.transfer_fee_rate
        if side == "sell":
            fees += amt * self.stamp_duty_rate
        return float(fees)

    def buy_total_cost(self, amount: float) -> float:
        return float(amount) + self.calculate_fees(amount, "buy")

    def sell_net_proceeds(self, amount: float) -> float:
        return float(amount) - self.calculate_fees(amount, "sell")


__all__ = ["FeeCalculator"]

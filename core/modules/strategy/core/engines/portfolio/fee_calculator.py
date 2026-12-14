"""Portfolio 成交费用计算。

本文件:
- FeeCalculator: 佣金 / 印花税 / 过户费；buy_total_cost / sell_net_proceeds
  边界: 负责费率数学；**市场费率 SSOT 仅在 market_rules**（``costs.fee_components``）
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Literal, Sequence, Tuple


def _component_bucket(row: Dict[str, Any]) -> str:
    return str(row.get("component") or row.get("key") or "").strip()


def _rates_from_components(
    components: Sequence[Dict[str, Any]],
    as_of_date: str,
) -> Tuple[float, float, float, float]:
    from core.modules.market_rules.core.services.effective_period import effective_on

    commission_rate = 0.0
    min_commission = 0.0
    stamp_duty_rate = 0.0
    transfer_fee_rate = 0.0
    for row in components or []:
        if not isinstance(row, dict) or not effective_on(row, as_of_date):
            continue
        bucket = _component_bucket(row)
        rate = float(row.get("rate") or 0.0)
        if bucket == "commission":
            commission_rate = rate
            if row.get("min_amount") is not None:
                min_commission = float(row.get("min_amount") or 0.0)
        elif bucket == "stamp_duty":
            stamp_duty_rate = rate
        elif bucket in {"transfer_fee", "transfer"}:
            transfer_fee_rate = rate
    return commission_rate, min_commission, stamp_duty_rate, transfer_fee_rate


@dataclass(frozen=True)
class FeeCalculator:
    """成交费用：佣金 + 过户费；卖出另加印花税。

    ``components`` 带生效区间时，``calculate_fees(..., as_of_date=)`` 按成交日取税率。
    标量字段是未传日期时的当前税率。
    """

    commission_rate: float = 0.0
    min_commission: float = 0.0
    stamp_duty_rate: float = 0.0
    transfer_fee_rate: float = 0.0
    components: tuple = field(default_factory=tuple)

    @classmethod
    def from_mounted_market_rules(cls) -> "FeeCalculator":
        """从已 mount 的 ``MarketRules.current().fee_components()`` 构建（生产主路径）。"""
        from core.modules.market_rules import MarketRules

        return cls.from_fee_components(MarketRules.current().fee_components())

    @classmethod
    def from_fee_components(cls, components: Sequence[Dict[str, Any]]) -> "FeeCalculator":
        """由 MR ``fee_components`` 列表解析数值。标量取当前（未截止）税率。"""
        rows = tuple(dict(c) for c in components or [] if isinstance(c, dict))
        commission_rate, min_commission, stamp_duty_rate, transfer_fee_rate = (
            _rates_from_components(rows, "")
        )
        return cls(
            commission_rate=commission_rate,
            min_commission=min_commission,
            stamp_duty_rate=stamp_duty_rate,
            transfer_fee_rate=transfer_fee_rate,
            components=rows,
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

    def rates_on(self, as_of_date: str = "") -> Tuple[float, float, float, float]:
        """返回 ``(佣金率, 最低佣金, 印花税率, 过户费率)``。"""
        if self.components:
            return _rates_from_components(self.components, as_of_date)
        return (
            self.commission_rate,
            self.min_commission,
            self.stamp_duty_rate,
            self.transfer_fee_rate,
        )

    def calculate_fees(
        self,
        amount: float,
        side: Literal["buy", "sell"],
        *,
        as_of_date: str = "",
    ) -> float:
        commission_rate, min_commission, stamp_duty_rate, transfer_fee_rate = (
            self.rates_on(as_of_date)
        )
        amt = max(float(amount or 0.0), 0.0)
        commission = max(amt * commission_rate, min_commission)
        fees = commission + amt * transfer_fee_rate
        if side == "sell":
            fees += amt * stamp_duty_rate
        return float(fees)

    def buy_total_cost(self, amount: float) -> float:
        return float(amount) + self.calculate_fees(amount, "buy")

    def sell_net_proceeds(self, amount: float) -> float:
        return float(amount) - self.calculate_fees(amount, "sell")


__all__ = ["FeeCalculator"]

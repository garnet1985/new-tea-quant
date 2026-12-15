"""战役归因入口：层差是一张规格表，行为在 AttributeBase。"""
from __future__ import annotations

from typing import Any, Dict, Mapping, Tuple, Type

from ..layers import pick_layer
from .base import AttributeBase

_LAYER_SPEC: Dict[str, Tuple[Tuple[str, ...], Tuple[Tuple[str, str], ...]]] = {
    "enum": (
        ("core.", "goal.", "data.", "sampling."),
        (
            ("enum", "total_opportunities"),
            ("enum", "trigger_ratio"),
            ("enum", "top_bucket_ratio"),
            ("enum", "cv"),
            ("enum", "stop_loss_ratio"),
            ("enum", "take_profit_ratio"),
        ),
    ),
    "price": (
        ("core.", "goal.", "simulation."),
        (
            ("price", "avg_roi"),
            ("price", "win_rate"),
            ("price", "total_profit"),
            ("price", "payoff_ratio"),
            ("price", "roi_p50"),
            ("price", "top5_trade_profit_share"),
            ("price", "top5_stock_profit_share"),
            ("price", "avg_roi_without_top5"),
            ("price", "take_profit_profit_share"),
            ("price", "stop_loss_profit_share"),
            ("price", "expire_profit_share"),
        ),
    ),
    "portfolio": (
        (),
        (
            ("portfolio", "total_return"),
            ("portfolio", "max_drawdown"),
            ("enum", "total_opportunities"),
            ("price", "win_rate"),
            ("price", "avg_roi"),
        ),
    ),
}


def _step(name: str, layer: str) -> Type[AttributeBase]:
    prefixes, outcomes = _LAYER_SPEC[layer]
    return type(
        name,
        (AttributeBase,),
        {
            "LAYER": layer,
            "KNOB_PREFIXES": prefixes,
            "OUTCOMES": outcomes,
            "__doc__": f"{layer} 层归因规格。",
        },
    )


EnumerateAttributeStep = _step("EnumerateAttributeStep", "enum")
PriceAttributeStep = _step("PriceAttributeStep", "price")
PortfolioAttributeStep = _step("PortfolioAttributeStep", "portfolio")

_BY_LAYER: Dict[str, Type[AttributeBase]] = {
    EnumerateAttributeStep.LAYER: EnumerateAttributeStep,
    PriceAttributeStep.LAYER: PriceAttributeStep,
    PortfolioAttributeStep.LAYER: PortfolioAttributeStep,
}


class AttributeStep:
    """``run(..., layer=)`` 分发到对应层的归因器。"""

    @classmethod
    def for_layer(cls, layer: Any) -> Type[AttributeBase]:
        """按层返回归因步骤类。"""
        return pick_layer(_BY_LAYER, layer, PortfolioAttributeStep)

    @classmethod
    def run(
        cls,
        gathered: Mapping[str, Any],
        *,
        layer: str = "",
    ) -> Dict[str, Any]:
        """跑该层的归因。"""
        return cls.for_layer(layer).run(gathered)


__all__ = [
    "AttributeBase",
    "AttributeStep",
    "EnumerateAttributeStep",
    "PriceAttributeStep",
    "PortfolioAttributeStep",
]

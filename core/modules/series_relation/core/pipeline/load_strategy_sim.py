"""从策略回测产物加载 (date, value) 点列 — 委托 Strategy Facade。"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Tuple

from core.modules.strategy import Strategy
from core.modules.strategy.contracts import StrategySimLoadError

__all__ = ["StrategySimLoadError", "load_strategy_sim_points"]


def load_strategy_sim_points(
    item: Mapping[str, Any],
    *,
    start_date: str = "",
    end_date: str = "",
    resolve_folder=None,
) -> Tuple[List[Tuple[str, float]], Dict[str, Any]]:
    """返回 ``(points, resolved_meta)``；失败抛 ``StrategySimLoadError``。"""
    return Strategy.load_sim_series_points(
        item,
        start_date=start_date,
        end_date=end_date,
        resolve_folder=resolve_folder,
    )

#!/usr/bin/env python3
"""最小报价单位（tick）解析。"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple


@dataclass(frozen=True)
class TickResolved:
    """解析后的 tick。"""

    size: float
    source: str = "default"  # default | size | band


class TickService:
    """固定 size，或按价格带 bands（升序 max_price；半开区间 price < max_price）。"""

    @staticmethod
    def parse_config(config: Optional[Dict[str, Any]]) -> Tuple[float, List[Tuple[float, float]]]:
        """返回 (default_size, bands[(max_price, tick), ...])；max_price 用 +inf 表示无上界。"""
        cfg = config if isinstance(config, dict) else {}
        try:
            default_size = float(cfg.get("size", 0.01) or 0.01)
        except (TypeError, ValueError):
            default_size = 0.01
        if default_size <= 0:
            default_size = 0.01

        bands: List[Tuple[float, float]] = []
        raw_bands = cfg.get("bands")
        if isinstance(raw_bands, list):
            for item in raw_bands:
                if not isinstance(item, dict):
                    continue
                try:
                    tick = float(item.get("tick") or 0)
                except (TypeError, ValueError):
                    continue
                if tick <= 0:
                    continue
                # 仅 max_price；缺省 = 无上界
                max_raw = item.get("max_price")
                if max_raw is None:
                    max_price = float("inf")
                else:
                    try:
                        max_price = float(max_raw)
                    except (TypeError, ValueError):
                        continue
                    if max_price <= 0:
                        continue
                bands.append((max_price, tick))
            bands.sort(key=lambda x: x[0])
        return default_size, bands

    @staticmethod
    def resolve(
        price: float,
        *,
        default_size: float,
        bands: Sequence[Tuple[float, float]],
    ) -> TickResolved:
        p = float(price or 0.0)
        if p < 0:
            p = 0.0
        for max_price, tick in bands:
            if p < max_price:
                return TickResolved(size=float(tick), source="band")
        if bands:
            return TickResolved(size=float(bands[-1][1]), source="band")
        return TickResolved(size=float(default_size), source="size" if default_size else "default")

    @staticmethod
    def round_to_tick(price: float, tick: float, *, mode: str = "nearest") -> float:
        """按 tick 取整；mode: nearest | floor | ceil。"""
        t = float(tick or 0.0)
        p = float(price or 0.0)
        if t <= 0:
            return p
        steps = p / t
        m = str(mode or "nearest").strip().lower()
        if m == "floor":
            n = math.floor(steps)
        elif m == "ceil":
            n = math.ceil(steps)
        else:
            n = int(math.floor(steps + 0.5))
        return round(n * t, 12)


__all__ = ["TickService", "TickResolved"]

#!/usr/bin/env python3
"""绝对价位涨跌限（如东证按昨收分档的日元限额）。"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple


class AbsoluteLimitService:
    """bands: ``[{max_price, limit}, ...]``，price < max_price 命中；limit 为绝对价差。"""

    @staticmethod
    def parse_bands(raw: Any) -> List[Tuple[float, float]]:
        bands: List[Tuple[float, float]] = []
        if not isinstance(raw, list):
            return bands
        for item in raw:
            if not isinstance(item, dict):
                continue
            try:
                limit = float(item.get("limit") or item.get("band") or 0)
            except (TypeError, ValueError):
                continue
            if limit <= 0:
                continue
            max_raw = item.get("max_price", item.get("up_to"))
            if max_raw is None:
                max_price = float("inf")
            else:
                try:
                    max_price = float(max_raw)
                except (TypeError, ValueError):
                    continue
                if max_price <= 0:
                    continue
            bands.append((max_price, limit))
        bands.sort(key=lambda x: x[0])
        return bands

    @staticmethod
    def resolve_limit(prev_close: float, bands: Sequence[Tuple[float, float]]) -> Optional[float]:
        p = float(prev_close or 0.0)
        if p <= 0 or not bands:
            return None
        for max_price, limit in bands:
            if p < max_price:
                return float(limit)
        return float(bands[-1][1])

    @staticmethod
    def compute_limit_prices(
        prev_close: float,
        bands: Sequence[Tuple[float, float]],
        *,
        price_decimals: int = 0,
    ) -> Tuple[float, float]:
        p = float(prev_close or 0.0)
        lim = AbsoluteLimitService.resolve_limit(p, bands)
        if lim is None or p <= 0:
            return 0.0, 0.0
        up = p + lim
        down = max(p - lim, 0.0)
        d = max(int(price_decimals), 0)
        return round(up, d), round(down, d)


__all__ = ["AbsoluteLimitService"]

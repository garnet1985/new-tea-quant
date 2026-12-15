"""FillMatcher — bar 上「能否成交 / 成交价模型」协议（不含滑点与涨跌停门闸）。

``next_open`` = **下一根 timeline bar 的 open**（亚日亦然），不是下一自然日。
MarketRules ``MatchingService`` 是标的 ID 匹配，勿与本协议混名。
"""

from __future__ import annotations

from typing import Any, Dict, Optional, Protocol

from core.modules.strategy.core.engines.shared.services.safe_values.safe_bar_value import (
    SafeBarValue,
)


class FillMatcher(Protocol):
    """可挂自定义撮合；默认 ``DefaultFillMatcher`` = 现有日线/亚日 bar 语义。"""

    def defer_exit(self, *, exit_price_model: str, pending_kind: Optional[str]) -> bool:
        """是否须等到更晚的 tick 再成交出场。"""

    def quote_enter(
        self,
        *,
        model: str,
        as_of: str,
        trigger_date: str,
        bar: Dict[str, Any],
        trigger_price: float,
        trigger_price_hfq: float,
        use_raw: bool = False,
        use_hfq: bool = False,
    ) -> Optional[float]:
        """进场报价（滑点 / tick round / 停牌涨停前）；不可成交则 ``None``。"""

    def quote_exit(
        self,
        *,
        model: str,
        as_of: str,
        bar: Dict[str, Any],
        defer_armed_as_of: Optional[str] = None,
        use_raw: bool = False,
        use_hfq: bool = False,
    ) -> Optional[float]:
        """出场报价（门闸前）；``defer_armed_as_of`` 用于 next_open 延期。"""


class DefaultFillMatcher:
    """默认：``next_open`` / ``touch`` / OHLC 与 Investment 历史行为一致。"""

    def defer_exit(self, *, exit_price_model: str, pending_kind: Optional[str]) -> bool:
        kind = str(pending_kind or "").strip().lower()
        if kind == "fill_retry":
            return False
        return str(exit_price_model or "").strip().lower() == "next_open"

    def quote_enter(
        self,
        *,
        model: str,
        as_of: str,
        trigger_date: str,
        bar: Dict[str, Any],
        trigger_price: float,
        trigger_price_hfq: float,
        use_raw: bool = False,
        use_hfq: bool = False,
    ) -> Optional[float]:
        if use_raw and use_hfq:
            raise ValueError("use_raw and use_hfq are mutually exclusive")
        trigger = str(trigger_date or "").strip()
        day = str(as_of or "").strip()
        if not trigger or not day:
            return None
        m = str(model or "touch").strip().lower()
        if m == "next_open":
            if day <= trigger:
                return None
            price = SafeBarValue.price_for_model(
                bar, "open", use_raw=use_raw, use_hfq=use_hfq
            )
        elif m == "touch":
            if day <= trigger:
                return None
            if not self.touch_limit_hit(bar, trigger_price):
                return None
            if use_hfq:
                price = float(trigger_price_hfq or 0.0)
            else:
                price = float(trigger_price or 0.0)
        elif m in {"close", "open"}:
            if day != trigger:
                return None
            price = SafeBarValue.price_for_model(
                bar, m, use_raw=use_raw, use_hfq=use_hfq
            )
        else:
            raise ValueError(f"unsupported enter_price: {m!r}")
        if (use_raw or use_hfq) and price <= 0:
            return None
        return float(price)

    def quote_exit(
        self,
        *,
        model: str,
        as_of: str,
        bar: Dict[str, Any],
        defer_armed_as_of: Optional[str] = None,
        use_raw: bool = False,
        use_hfq: bool = False,
    ) -> Optional[float]:
        if use_raw and use_hfq:
            raise ValueError("use_raw and use_hfq are mutually exclusive")
        armed = str(defer_armed_as_of or "").strip()
        day = str(as_of or "").strip()
        if armed and day and day <= armed:
            return None
        m = str(model or "close").strip().lower() or "close"
        exit_price = SafeBarValue.price_for_model(
            bar, m, use_raw=use_raw, use_hfq=use_hfq
        )
        if (use_raw or use_hfq) and exit_price <= 0:
            return None
        return float(exit_price)

    @staticmethod
    def touch_limit_hit(bar: Dict[str, Any], limit: float) -> bool:
        low = SafeBarValue.float(bar, "low")
        high = SafeBarValue.float(bar, "high")
        return low <= float(limit) <= high


def quote_level_exit(
    bar: Dict[str, Any],
    target_hfq: float,
    *,
    downward: bool,
    use_raw: bool = False,
    use_hfq: bool = False,
) -> Optional[float]:
    """比例止损止盈的成交价。

    开盘已在档位外侧或贴住档位时用开盘价。否则用档位价，并按这根 K 线的
    后复权与前复权 / 未复权对照换到同一层。
    """
    if use_raw and use_hfq:
        raise ValueError("use_raw and use_hfq are mutually exclusive")
    target = float(target_hfq or 0.0)
    if target <= 0:
        return None
    open_hfq = SafeBarValue.optional_float(bar, "open", use_hfq=True)
    gapped = False
    if open_hfq is not None and open_hfq > 0:
        if downward and open_hfq <= target:
            gapped = True
        if (not downward) and open_hfq >= target:
            gapped = True
    if gapped:
        if use_hfq:
            return float(open_hfq)
        layer_open = SafeBarValue.optional_float(
            bar, "open", use_raw=use_raw, use_hfq=False
        )
        if layer_open is None or layer_open <= 0:
            return None
        return float(layer_open)
    if use_hfq:
        return target
    mapped = _map_hfq_to_layer(bar, target, use_raw=use_raw)
    if mapped is None or mapped <= 0:
        return None
    return float(mapped)


def _map_hfq_to_layer(
    bar: Dict[str, Any],
    target_hfq: float,
    *,
    use_raw: bool,
) -> Optional[float]:
    if use_raw:
        try:
            adj = float(bar.get("adj_factor") or 0.0)
        except (TypeError, ValueError):
            adj = 0.0
        if adj > 0:
            return float(target_hfq) / adj
    pairs: list[tuple[float, float]] = []
    for key in ("open", "high", "low", "close"):
        hfq_px = SafeBarValue.optional_float(bar, key, use_hfq=True)
        other = SafeBarValue.optional_float(bar, key, use_raw=use_raw)
        if hfq_px is None or other is None or hfq_px <= 0:
            continue
        pairs.append((float(hfq_px), float(other)))
    if not pairs:
        return float(target_hfq)
    span = _widest_pair(pairs)
    if span is not None:
        (h0, o0), (h1, o1) = span
        if abs(o1 / h1 - o0 / h0) > 1e-6:
            scale = (o1 - o0) / (h1 - h0)
            return o0 + (float(target_hfq) - h0) * scale
    h0, o0 = pairs[0]
    return float(target_hfq) * (o0 / h0)


def _widest_pair(
    pairs: list[tuple[float, float]],
) -> Optional[tuple[tuple[float, float], tuple[float, float]]]:
    """两档后复权至少差 0.01 才用来插值，避免开盘和最高几乎重合时放大误差。"""
    best = None
    best_gap = 0.0
    for index, left in enumerate(pairs):
        for right in pairs[index + 1 :]:
            gap = abs(left[0] - right[0])
            if gap >= 0.01 and gap > best_gap:
                best = (left, right)
                best_gap = gap
    return best


DEFAULT_FILL_MATCHER = DefaultFillMatcher()


__all__ = [
    "FillMatcher",
    "DefaultFillMatcher",
    "DEFAULT_FILL_MATCHER",
    "quote_level_exit",
]

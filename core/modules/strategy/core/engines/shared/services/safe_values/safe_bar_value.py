"""K 线 bar 安全取值（缺/坏字段不中断 pipeline）。

消费者: scanner, enumerator, price_factor
其它: Investment tick

本文件:
- PriceLayer: qfq（顶层）/ raw / hfq
- SafeBarValue: 从 bar 读某一层的价，并把后复权档位价换到目标层
  边界: 只负责取值和层换算；不负责成交门闸或 DataManager 装载
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


class PriceLayer:
    """K 线价格层。顶层字段是前复权，``raw`` 不复权，``hfq`` 后复权。"""

    QFQ = "qfq"
    RAW = "raw"
    HFQ = "hfq"

    @staticmethod
    def parse(layer: str) -> str:
        name = str(layer or PriceLayer.QFQ).strip().lower() or PriceLayer.QFQ
        if name not in {PriceLayer.QFQ, PriceLayer.RAW, PriceLayer.HFQ}:
            raise ValueError(f"unknown price layer: {layer!r}")
        return name


class SafeBarValue:
    """从 K 线 dict 安全取数。

    职责: 缺字段 / 坏类型时给 default（或 ``None``）并打 warning，避免挂掉 tick/pipeline。
    """

    @classmethod
    def float(
        cls,
        bar: Any,
        key: str,
        *,
        layer: str = PriceLayer.QFQ,
        default: float = 0.0,
    ) -> float:
        """必取浮点；失败返回 ``default`` 并 warning。"""
        name = PriceLayer.parse(layer)
        source, src_err = cls._source(bar, layer=name)
        if source is None:
            cls._warn(key, layer=name, reason=src_err or "no source", default=default)
            return float(default)
        if key not in source or source.get(key) in (None, ""):
            cls._warn(key, layer=name, reason="missing", default=default)
            return float(default)
        try:
            return float(source[key])
        except (TypeError, ValueError):
            cls._warn(
                key,
                layer=name,
                reason=f"not numeric: {source.get(key)!r}",
                default=default,
            )
            return float(default)

    @classmethod
    def optional_float(
        cls,
        bar: Any,
        key: str,
        *,
        layer: str = PriceLayer.QFQ,
    ) -> Optional[float]:
        """可选浮点；缺失返回 ``None``（不 warning）；坏类型 warning 后返回 ``None``。"""
        name = PriceLayer.parse(layer)
        source, src_err = cls._source(bar, layer=name)
        if source is None:
            if src_err:
                cls._warn(key, layer=name, reason=src_err, default=None)
            return None
        if key not in source or source.get(key) in (None, ""):
            return None
        try:
            return float(source[key])
        except (TypeError, ValueError):
            cls._warn(
                key,
                layer=name,
                reason=f"not numeric: {source.get(key)!r}",
                default=None,
            )
            return None

    @classmethod
    def volume(cls, bar: Any) -> Optional[float]:
        """成交量（股）；缺失/非正 → ``None``（缺失不 warning）。"""
        vol = cls.optional_float(bar, "volume")
        if vol is None or vol <= 0:
            return None
        return vol

    @classmethod
    def price_for_model(
        cls,
        bar: Any,
        model: str,
        *,
        layer: str = PriceLayer.QFQ,
        default: float = 0.0,
    ) -> float:
        """按 tradability 价模型取价；``next_open`` → 本根 ``open``。

        未知 model：warning 后回退 ``close``。
        """
        name = PriceLayer.parse(layer)
        key = str(model or "close").strip().lower() or "close"
        if key == "next_open":
            key = "open"
        if key not in {"open", "high", "low", "close", "pre_close"}:
            cls._warn(
                key,
                layer=name,
                reason=f"unsupported price model {model!r}; fallback close",
                default=default,
            )
            key = "close"
        return cls.float(bar, key, layer=name, default=default)

    @classmethod
    def map_from_hfq(
        cls,
        bar: Any,
        target_hfq: float,
        *,
        layer: str,
    ) -> Optional[float]:
        """把后复权价换到 ``layer``。后复权层原样返回。

        未复权优先除以 ``adj_factor``。否则用这根 K 线里跨度够大的两档对照；
        开盘和最高几乎重合时不插值，避免把微小价差放大。
        """
        name = PriceLayer.parse(layer)
        target = float(target_hfq or 0.0)
        if name == PriceLayer.HFQ:
            return target
        if name == PriceLayer.RAW and isinstance(bar, dict):
            try:
                adj = float(bar.get("adj_factor") or 0.0)
            except (TypeError, ValueError):
                adj = 0.0
            if adj > 0:
                return target / adj
        pairs: list[tuple[float, float]] = []
        for key in ("open", "high", "low", "close"):
            hfq_px = cls.optional_float(bar, key, layer=PriceLayer.HFQ)
            other = cls.optional_float(bar, key, layer=name)
            if hfq_px is None or other is None or hfq_px <= 0:
                continue
            pairs.append((float(hfq_px), float(other)))
        if not pairs:
            return target
        span = _widest_pair(pairs)
        if span is not None:
            (h0, o0), (h1, o1) = span
            if h1 != 0 and h0 != 0 and abs(o1 / h1 - o0 / h0) > 1e-6:
                scale = (o1 - o0) / (h1 - h0)
                return o0 + (target - h0) * scale
        h0, o0 = pairs[0]
        if h0 == 0:
            return target
        return target * (o0 / h0)

    @classmethod
    def _source(
        cls,
        bar: Any,
        *,
        layer: str,
    ) -> tuple[Optional[Dict[str, Any]], Optional[str]]:
        if not isinstance(bar, dict):
            return None, f"bar is not dict: {type(bar).__name__}"
        if layer == PriceLayer.HFQ:
            hfq = bar.get("hfq")
            if not isinstance(hfq, dict):
                return None, "bar['hfq'] missing or not dict"
            return hfq, None
        if layer == PriceLayer.QFQ:
            return bar, None
        raw = bar.get("raw")
        if not isinstance(raw, dict):
            return None, "bar['raw'] missing or not dict"
        return raw, None

    @classmethod
    def _warn(
        cls,
        key: str,
        *,
        layer: str,
        reason: str,
        default: Any,
    ) -> None:
        logger.warning(
            "SafeBarValue: key=%s layer=%s reason=%s → default=%r",
            key,
            layer,
            reason,
            default,
        )


def _widest_pair(
    pairs: list[tuple[float, float]],
) -> Optional[tuple[tuple[float, float], tuple[float, float]]]:
    """两档后复权至少差 0.01 才用来插值。"""
    best = None
    best_gap = 0.0
    for index, left in enumerate(pairs):
        for right in pairs[index + 1 :]:
            gap = abs(left[0] - right[0])
            if gap >= 0.01 and gap > best_gap:
                best = (left, right)
                best_gap = gap
    return best


__all__ = ["PriceLayer", "SafeBarValue"]

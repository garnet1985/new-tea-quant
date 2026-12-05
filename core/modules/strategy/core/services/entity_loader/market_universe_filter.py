"""按 ``settings.market_id`` / 默认市场过滤实体宇宙（多市场同库）。

本文件:
- filter_entity_ids_for_market: 用 MarketRules ``data.universe_id_pattern`` + MatchingService
  边界: 只缩宇宙；不读 DB、不替代 stock_list_filter / sampling
"""

from __future__ import annotations

import logging
from typing import Any, List, Optional, Sequence

logger = logging.getLogger(__name__)


def filter_entity_ids_for_market(
    entity_ids: Sequence[str],
    *,
    market_id: str = "",
) -> List[str]:
    """保留匹配当前市场 ``universe_id_pattern`` 的 id；无 pattern 则原样去空白去重。"""
    normalized = _normalize(entity_ids)
    if not normalized:
        return []
    try:
        from core.modules.market_rules import MarketRules
        from core.modules.market_rules.core.services.matching_service import (
            MatchingService,
        )

        mid = MarketRules.resolve_market_id(str(market_id or "").strip())
        pattern = MarketRules.for_market(mid).universe_id_pattern()
    except Exception as exc:
        logger.warning(
            "market universe filter skipped (resolve failed): market_id=%r err=%s",
            market_id,
            exc,
        )
        return normalized
    if not pattern:
        return normalized
    matching = {"id_pattern": pattern}
    out = [
        sid for sid in normalized if MatchingService.match_stock_id(sid, matching)
    ]
    if len(out) != len(normalized):
        logger.debug(
            "market universe filter: market_id=%s pattern=%r %d → %d",
            mid,
            pattern,
            len(normalized),
            len(out),
        )
    return out


def market_id_from_settings(settings: Any) -> str:
    """从 StrategySettings / mapping 取 ``market_id``（可空 → resolve 走默认）。"""
    if settings is None:
        return ""
    raw = getattr(settings, "raw_settings", None)
    if isinstance(raw, dict):
        return str(raw.get("market_id") or "").strip()
    if isinstance(settings, dict):
        return str(settings.get("market_id") or "").strip()
    return ""


def _normalize(ids: Optional[Sequence[object]]) -> List[str]:
    out: List[str] = []
    seen = set()
    for item in ids or ():
        sid = str(item or "").strip()
        if not sid or sid in seen:
            continue
        seen.add(sid)
        out.append(sid)
    return out


__all__ = [
    "filter_entity_ids_for_market",
    "market_id_from_settings",
]

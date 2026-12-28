#!/usr/bin/env python3
"""Market Rules 门面 — 进程级挂载当前市场规则。"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional

from core.modules.market_rules.core.loader import (
    discover_market_ids,
    load_market_config,
    source_label,
)
from core.modules.market_rules.core.market_ruleset import MarketRuleset

LotFieldProvider = Callable[[str, str], Optional[Any]]
# (stock_id, date, data_key, tag_id) → True | period list | None
PeriodProvider = Callable[[str, str, str, str], Any]


class MarketRules:
    """市场规则门面（配置挂载，非 run 传参）。

    主路径：``mount(market_id)`` → 各处 ``current()`` 询问。
    """

    _current: Optional[MarketRuleset] = None
    _lot_field_provider: Optional[LotFieldProvider] = None
    _period_provider: Optional[PeriodProvider] = None

    @classmethod
    def mount(cls, market_id: str) -> MarketRuleset:
        """挂载（或切换）当前市场规则。"""
        ruleset = cls._load(market_id)
        cls._current = ruleset
        # lot / period provider 须由 strategy 注入已 load 的 contract 快照；MR 不读库
        return ruleset

    @classmethod
    def current(cls) -> MarketRuleset:
        """当前已挂载规则；未 mount 则 RuntimeError。"""
        if cls._current is None:
            raise RuntimeError("No market rules mounted; call MarketRules.mount(market_id) first")
        return cls._current

    @classmethod
    def market_id(cls) -> str:
        return cls.current().market_id

    @classmethod
    def reset(cls) -> None:
        """清除挂载（测试后门）。"""
        cls._current = None
        cls._lot_field_provider = None
        cls._period_provider = None

    @classmethod
    def set_lot_field_provider(cls, provider: Optional[LotFieldProvider]) -> None:
        """注入标的级手数查询（``instrument_maps.lot.source=data``）。

        数据由调用方一次 load 后注入；本模块只做查找，不读表。
        """
        cls._lot_field_provider = provider

    @classmethod
    def lot_field_provider(cls) -> Optional[LotFieldProvider]:
        return cls._lot_field_provider

    @classmethod
    def set_period_provider(cls, provider: Optional[PeriodProvider]) -> None:
        """注入时段查询（停牌 / IPO 窗口等 ``match_on=data_period``）。

        数据由调用方一次 load 后注入；本模块只做判定，不读表。
        """
        cls._period_provider = provider

    @classmethod
    def period_provider(cls) -> Optional[PeriodProvider]:
        return cls._period_provider

    @classmethod
    def available_ids(cls) -> List[str]:
        return discover_market_ids()

    @classmethod
    def default_market_id(cls) -> str:
        """``data.json`` → ``default_market_id``（缺省则报错，不偷 A 股）。"""
        from core.infra.project_context import ProjectContext

        mid = str(ProjectContext.config.get_default_market_id() or "").strip()
        if not mid:
            raise ValueError("data.json default_market_id 未配置或为空")
        return mid

    @classmethod
    def resolve_market_id(cls, market_id: str = "") -> str:
        """非空 ``market_id``，否则 ``default_market_id()``。"""
        mid = str(market_id or "").strip()
        return mid or cls.default_market_id()

    @classmethod
    def resolve_calendar_market_id(cls, market_id: str = "") -> str:
        """解析日历市场键（``meta.calendar``）；不回退 SSE。"""
        mid = cls.resolve_market_id(market_id)
        if cls._current is not None and cls._current.market_id == mid:
            cal = cls._current.calendar_market_id()
        else:
            cal = cls.for_market(mid).calendar_market_id()
        cal = str(cal or "").strip()
        if not cal:
            raise ValueError(f"market {mid!r} meta.calendar 未配置")
        return cal

    @classmethod
    def for_market(cls, market_id: str) -> MarketRuleset:
        """加载实例但不切换 current（少用）。"""
        return cls._load(market_id)

    @classmethod
    def list_catalog_entries(cls) -> List[Dict[str, Any]]:
        """供 CLI ``ls market_rules``：id / name / source / mounted。"""
        mounted = cls._current.market_id if cls._current is not None else ""
        rows: List[Dict[str, Any]] = []
        for mid in discover_market_ids():
            try:
                cfg = load_market_config(mid)
            except ValueError:
                continue
            meta = cfg.get("meta") if isinstance(cfg.get("meta"), dict) else {}
            name = str(meta.get("name") or "").strip()
            rows.append(
                {
                    "key": mid,
                    "market_id": mid,
                    "name": name,
                    "source": source_label(mid),
                    "mounted": mid == mounted,
                }
            )
        return rows

    @classmethod
    def _load(cls, market_id: str) -> MarketRuleset:
        mid = str(market_id or "").strip()
        if not mid:
            raise ValueError("market_id is required")
        return MarketRuleset(load_market_config(mid))


__all__ = ["MarketRules"]

"""Portfolio 入场挑选与 ``select_portfolio_entries`` 编排。

本文件:
- EntrySelector: 按 max_portfolio_size + 顺序选 Opportunity（不算 sizing）
- EnterSelection: 钩子 / 跨日 held 容量 / 事件过滤编排
  边界: 负责「选谁进组合」；不负责股数计算（AllocationStrategy）或账户回放
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Sequence, Set

from core.modules.strategy.core.engines.portfolio.data_class import PortfolioEvent
from core.modules.strategy.core.engines.portfolio.opportunity_ranker import (
    OpportunityRanker,
)
from core.modules.strategy.core.engines.shared.data_class.opportunity import Opportunity
from core.modules.strategy.core.engines.shared.services.strategy_settings.strategy_settings import (
    StrategySettings,
)
from core.modules.strategy.core.hooks.hook_params import Opportunities, open_context
from core.modules.strategy.core.hooks.runtime import StrategyHookRuntime


@dataclass(frozen=True)
class EntrySelector:
    """按配置挑选当日要进入组合的机会（只选谁，不算买多少）。

    不含仓位 sizing（equal_capital / equal_shares / kelly）；那是 AllocationStrategy 的事。
    """

    max_portfolio_size: int

    @classmethod
    def from_strategy_settings(cls, settings: StrategySettings) -> "EntrySelector":
        size = int(settings.portfolio.allocation.max_portfolio_size or 0)
        if size <= 0:
            raise ValueError("max_portfolio_size 必须 > 0")
        return cls(max_portfolio_size=size)

    @staticmethod
    def opportunity_id(opportunity: Opportunity) -> str:
        return str(getattr(opportunity.meta, "opportunity_id", "") or "").strip()

    @staticmethod
    def entity_id(opportunity: Opportunity) -> str:
        stock = getattr(opportunity, "stock", None)
        if stock is None:
            return ""
        return str(getattr(stock, "id", "") or "").strip()

    @classmethod
    def selection_key(cls, entity_id: str, investment_id: str) -> str:
        """跨股唯一键（裸 investment_id 会在多标的间碰撞）。"""
        return f"{str(entity_id or '').strip()}:{str(investment_id or '').strip()}"

    @classmethod
    def opportunity_selection_key(cls, opportunity: Opportunity) -> str:
        oid = cls.opportunity_id(opportunity)
        eid = cls.entity_id(opportunity)
        if ":" in oid:
            return oid
        return cls.selection_key(eid, oid)

    @classmethod
    def event_selection_key(cls, event: PortfolioEvent) -> str:
        return cls.selection_key(
            str(event.entity_id or "").strip(),
            str(event.investment_id or "").strip(),
        )

    def remaining_slots(self, held_entity_ids: Set[str]) -> int:
        held = {str(x or "").strip() for x in held_entity_ids if str(x or "").strip()}
        return max(0, int(self.max_portfolio_size) - len(held))

    def pick(
        self,
        available: Sequence[Opportunity],
        *,
        held_entity_ids: Optional[Set[str]] = None,
    ) -> List[Opportunity]:
        """按 ``available`` 顺序挑选；跳过已持仓 entity；至多填满剩余槽位。"""
        held = {
            str(x or "").strip()
            for x in (held_entity_ids or set())
            if str(x or "").strip()
        }
        remaining = self.remaining_slots(held)
        if remaining <= 0:
            return []

        picked: List[Opportunity] = []
        seen_entities = set(held)
        for opp in available or []:
            if remaining <= 0:
                break
            eid = self.entity_id(opp)
            oid = self.opportunity_id(opp)
            if not oid:
                continue
            if eid and eid in seen_entities:
                continue
            picked.append(opp)
            if eid:
                seen_entities.add(eid)
            remaining -= 1
        return picked

    def pick_ids(
        self,
        available: Sequence[Opportunity],
        *,
        held_entity_ids: Optional[Set[str]] = None,
    ) -> List[str]:
        return [
            self.opportunity_selection_key(opp)
            for opp in self.pick(available, held_entity_ids=held_entity_ids)
            if self.opportunity_selection_key(opp)
        ]

    def account_snapshot(self, held_entity_ids: Set[str]) -> Dict[str, Any]:
        """供 ``Opportunities.account`` 使用的容量快照。"""
        held = sorted(
            str(x or "").strip() for x in held_entity_ids if str(x or "").strip()
        )
        return {
            "max_portfolio_size": int(self.max_portfolio_size),
            "open_position_count": len(held),
            "held_entity_ids": held,
            "remaining_slots": self.remaining_slots(set(held)),
        }


@dataclass
class EnterSelection:
    """``select_portfolio_entries`` 编排：按日选仓并过滤事件。"""

    settings: StrategySettings
    strategy_name: str
    selector: EntrySelector
    hook_runtime: Optional[StrategyHookRuntime] = None

    @classmethod
    def create(
        cls,
        *,
        settings: StrategySettings,
        strategy_name: str,
        hook_runtime: Optional[StrategyHookRuntime] = None,
        selector: Optional[EntrySelector] = None,
    ) -> "EnterSelection":
        return cls(
            settings=settings,
            strategy_name=str(strategy_name or ""),
            selector=selector or EntrySelector.from_strategy_settings(settings),
            hook_runtime=hook_runtime,
        )

    @staticmethod
    def normalize_selected_ids(
        available: Sequence[Opportunity],
        selected: Optional[Sequence[Any]],
    ) -> List[str]:
        """将钩子返回的 Opportunity 规范为 selection_key 列表。

        只认当日 available 里的对象。字符串和其它类型忽略。
        """
        available_ids = {
            EntrySelector.opportunity_selection_key(opp)
            for opp in available
            if EntrySelector.opportunity_selection_key(opp)
        }
        out: List[str] = []
        seen: Set[str] = set()
        for item in selected or []:
            if not isinstance(item, Opportunity):
                continue
            oid = EntrySelector.opportunity_selection_key(item)
            if not oid or oid not in available_ids or oid in seen:
                continue
            seen.add(oid)
            out.append(oid)
        return out

    @staticmethod
    def filter_events(
        events: Sequence[PortfolioEvent],
        selected_ids: Set[str],
    ) -> List[PortfolioEvent]:
        """只保留选中 investment 的 buy/sell 事件。"""
        keep = {str(x or "").strip() for x in selected_ids if str(x or "").strip()}
        return [
            event
            for event in events
            if EntrySelector.event_selection_key(event) in keep
        ]

    def select_for_date(
        self,
        *,
        date: str,
        available: Sequence[Opportunity],
        held_entity_ids: Set[str],
    ) -> List[str]:
        """挑选当日 members。钩子优先；否则按 opportunity_selection 排序后填槽。"""
        opps = list(available or [])
        if not opps:
            return []

        snapshot = self.selector.account_snapshot(held_entity_ids)
        use_hook = (
            self.hook_runtime is not None
            and self.hook_runtime.is_overridden("select_portfolio_entries")
        )
        if use_hook:
            ctx = open_context(
                strategy_key=self.strategy_name,
                settings=self.settings,
                sample_list=[],
            )
            selected = self.hook_runtime.call(
                "select_portfolio_entries",
                ctx,
                Opportunities(opps, account=snapshot),
            )
            return self.normalize_selected_ids(opps, selected)

        allocation = self.settings.portfolio.allocation
        if allocation.opportunity_selection_mode:
            opps = OpportunityRanker.order(
                opps,
                allocation.opportunity_selection,
                mode=allocation.opportunity_selection_mode,
                base_data_key=self.settings.data.base_data_key,
                held_entity_ids=held_entity_ids,
            )
        return self.selector.pick_ids(opps, held_entity_ids=held_entity_ids)

    def apply(
        self,
        events: Sequence[PortfolioEvent],
        opportunities_by_id: Dict[str, Opportunity],
        *,
        on_progress: Optional[Callable[[int, int, str], None]] = None,
    ) -> List[PortfolioEvent]:
        """按日挑选 portfolio members，过滤未选中的 investment 事件。

        跨日维护持仓：当天先按卖出减少剩余仓位，只在该股票已无剩余时释放名额，再挑买入。
        ``on_progress(done, total, description)`` 按交易日推进（可选）。
        """
        # 先按日建索引，避免「每个交易日扫全量事件」的 O(日×事件)
        by_date: Dict[str, List[PortfolioEvent]] = defaultdict(list)
        for event in events:
            d = str(event.date or "").strip()
            if d:
                by_date[d].append(event)
        dates = sorted(by_date.keys())
        selected: Set[str] = set()
        held_entities: Set[str] = set()
        # 选中机会尚未卖掉的原始仓位比例。1 = 满仓，0 = 已清空。
        open_remaining: Dict[str, float] = {}
        inv_entity: Dict[str, str] = {
            key: EntrySelector.entity_id(opp)
            for key, opp in opportunities_by_id.items()
            if key and EntrySelector.entity_id(opp)
        }
        for event in events:
            key = EntrySelector.event_selection_key(event)
            eid = str(event.entity_id or "").strip()
            if key and eid:
                inv_entity.setdefault(key, eid)

        n_dates = len(dates)
        if on_progress is not None and n_dates > 0:
            on_progress(0, n_dates, "选仓")
        for index, date in enumerate(dates):
            day_events = by_date[date]
            for event in day_events:
                if not event.is_sell():
                    continue
                key = EntrySelector.event_selection_key(event)
                if key not in selected:
                    continue
                eid = inv_entity.get(key) or str(event.entity_id or "").strip()
                if _apply_sell_remaining(open_remaining, key, event.exit_ratio):
                    if eid and not _entity_still_open(open_remaining, inv_entity, eid):
                        held_entities.discard(eid)

            day_buys = [e for e in day_events if e.is_buy()]
            available: List[Opportunity] = []
            for buy in day_buys:
                key = EntrySelector.event_selection_key(buy)
                opp = opportunities_by_id.get(key)
                if opp is not None:
                    available.append(opp)

            picked_ids = self.select_for_date(
                date=date,
                available=available,
                held_entity_ids=held_entities,
            )
            for key in picked_ids:
                selected.add(key)
                eid = inv_entity.get(key, "")
                if not eid:
                    opp = opportunities_by_id.get(key)
                    if opp is not None:
                        eid = EntrySelector.entity_id(opp)
                if not eid and ":" in key:
                    eid = key.split(":", 1)[0]
                if not eid:
                    for buy in day_buys:
                        if EntrySelector.event_selection_key(buy) == key:
                            eid = str(buy.entity_id or "").strip()
                            break
                if eid:
                    held_entities.add(eid)
                    inv_entity[key] = eid
                    open_remaining[key] = 1.0

            if on_progress is not None and n_dates > 0:
                on_progress(index + 1, n_dates, f"选仓 {date}")

        return self.filter_events(events, selected)


def _apply_sell_remaining(
    open_remaining: Dict[str, float],
    key: str,
    exit_ratio: float,
) -> bool:
    """扣掉这次卖出的原始仓位比例。返回是否已经清空。``exit_ratio >= 1`` 表示卖掉剩余全部。"""
    try:
        ratio = float(exit_ratio)
    except (TypeError, ValueError):
        ratio = 1.0
    if ratio <= 0:
        ratio = 1.0
    if ratio >= 1.0 - 1e-12:
        open_remaining.pop(key, None)
        return True
    left = max(0.0, float(open_remaining.get(key, 1.0)) - ratio)
    if left <= 1e-9:
        open_remaining.pop(key, None)
        return True
    open_remaining[key] = left
    return False


def _entity_still_open(
    open_remaining: Dict[str, float],
    inv_entity: Dict[str, str],
    entity_id: str,
) -> bool:
    for key in open_remaining:
        if inv_entity.get(key) == entity_id:
            return True
    return False


__all__ = [
    "EnterSelection",
    "EntrySelector",
]

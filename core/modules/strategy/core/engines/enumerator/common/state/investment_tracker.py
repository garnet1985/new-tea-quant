"""单 entity 上的 Investment 生命周期 tracker（entity / slice Executor 共用）。

调用链:
  BE Timeline.drive
    → JobExecutor.on_tick
    → EntityTaskState / SliceTaskState.on_calendar_day
    → InvestmentTracker.process_tick(as_of, bar)
         pending_exit.try_exit → pending_enter.try_enter → open.check_targets
    →（同日 scan 后）register_from_opportunity → 再 process_tick

本文件:
- InvestmentTracker: 分桶编排 Investment 生命周期反应
  边界: 负责单股时间线状态；不负责选股、数据加载或报告落盘
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence

from core.infra.project_context import ProjectContext
from core.modules.strategy.core.engines.shared.data_class import (
    Investment,
    Lifecycle,
    Opportunity,
)
from core.modules.strategy.core.engines.shared.services.strategy_settings.strategy_settings import (
    StrategySettings,
)


@dataclass
class InvestmentTracker:
    """单只股票（entity）在完整 calendar 上的枚举状态。

    边界:
    - 负责: 注册机会；按分桶调用 try_enter / check_targets / try_exit / settle
    - 不负责: 选股、数据加载、报告落盘
    - 调用方: EntityTaskState / SliceTaskState（entity / slice 共用）

    生命周期分桶:
    - ``pending_enter``：``PENDING_TO_ENTER``（条件未齐，如等次日 open）
    - ``open``：``OPEN``
    - ``pending_exit``：``PENDING_TO_EXIT``
    - ``completed``：``COMPLETE``
    """

    entity_id: str
    pending_enter: List[Investment] = field(default_factory=list)
    open: List[Investment] = field(default_factory=list)
    pending_exit: List[Investment] = field(default_factory=list)
    completed: List[Investment] = field(default_factory=list)
    extras: Dict[str, Any] = field(default_factory=dict)
    _investment_index: int = field(default=0, repr=False)

    @property
    def has_live(self) -> bool:
        """仍有未完结 investment。"""
        return bool(self.pending_enter or self.open or self.pending_exit)

    def investment_count(self) -> int:
        return (
            len(self.pending_enter)
            + len(self.open)
            + len(self.pending_exit)
            + len(self.completed)
        )

    def process_tick(self, as_of: str, bar: Dict[str, Any]) -> None:
        """一个 calendar step：pending_exit → pending_enter → open。"""
        as_of = str(as_of or "").strip()
        next_pending_enter: List[Investment] = []
        next_open: List[Investment] = []
        next_pending_exit: List[Investment] = []

        for investment in self.pending_exit:
            investment.try_exit(as_of, bar)
            self._place_after_react(
                investment, next_pending_enter, next_open, next_pending_exit
            )

        for investment in self.pending_enter:
            investment.try_enter(as_of, bar)
            # 本 tick 刚入场 → 进 open，不跑 check_targets
            self._place_after_react(
                investment, next_pending_enter, next_open, next_pending_exit
            )

        for investment in self.open:
            investment.check_targets(as_of, bar)
            self._place_after_react(
                investment, next_pending_enter, next_open, next_pending_exit
            )

        self.pending_enter = next_pending_enter
        self.open = next_open
        self.pending_exit = next_pending_exit

    def _place_after_react(
        self,
        investment: Investment,
        next_pending_enter: List[Investment],
        next_open: List[Investment],
        next_pending_exit: List[Investment],
    ) -> None:
        life = investment.lifecycle
        if life == Lifecycle.COMPLETE:
            self.completed.append(investment)
        elif life == Lifecycle.PENDING_TO_ENTER:
            next_pending_enter.append(investment)
        elif life == Lifecycle.PENDING_TO_EXIT:
            next_pending_exit.append(investment)
        elif life == Lifecycle.OPEN:
            next_open.append(investment)
        else:
            next_open.append(investment)

    def register_from_opportunity(
        self,
        opportunity: Opportunity,
        *,
        settings: StrategySettings,
        open_dates: Sequence[str],
        strategy_name: str,
        stock_info: Dict[str, Any],
        trigger_date: str,
        trigger_price: float,
        trigger_price_raw: float = 0.0,
        trigger_price_hfq: float = 0.0,
        status_tags_provider: Any = None,
        hook_runtime: Any = None,
    ) -> Optional[Investment]:
        """Scan 命中：Opportunity → Investment（``PENDING_TO_ENTER``）→ ``pending_enter``。

        ``skip_enter_when`` 命中触发日状态时不注册（枚举结果也不保留）。
        已有未完结仓（待进场 / 持仓 / 待出场）时不再叠第二笔。
        """
        if self.has_live:
            return None
        self._investment_index += 1
        opportunity.bind_scan_context(
            strategy_name=strategy_name,
            stock_id=self.entity_id,
            stock_info=stock_info,
            trigger_date=trigger_date,
            trigger_price=trigger_price,
            trigger_price_raw=trigger_price_raw,
            trigger_price_hfq=trigger_price_hfq,
            opportunity_index=self._investment_index,
            market_id=ProjectContext.config.get_default_market_id(),
        )
        investment = Investment.create_from_opportunity(
            opportunity,
            settings=settings,
            open_dates=open_dates,
            status_tags_provider=status_tags_provider,
            hook_runtime=hook_runtime,
        )
        skip = settings.simulation.risk_control.should_skip_enter(
            status_tags=investment.status_tags_at_trigger()
        )
        if skip:
            return None
        self.pending_enter.append(investment)
        return investment

    def finish_sample(self, bar: Optional[Dict[str, Any]]) -> None:
        """样本结束不把持仓当成成交。

        还没进场的，按 ``no_next_tick`` 收口：放弃，或按最后收盘价进场后保持持仓。
        已经持仓的留在开放桶里，由资金层盯市，不写胜率。
        """
        pending = list(self.pending_enter)
        self.pending_enter.clear()
        usable = bar if isinstance(bar, dict) and bar else None
        for investment in pending:
            if usable is not None and hasattr(investment, "resolve_pending_entry"):
                investment.resolve_pending_entry(usable)
            elif hasattr(investment, "lifecycle"):
                investment.lifecycle = Lifecycle.COMPLETE
            if getattr(investment, "lifecycle", None) == Lifecycle.OPEN:
                self.open.append(investment)
            else:
                self.completed.append(investment)

    def settle_incomplete(
        self,
        as_of: str,
        bar: Dict[str, Any],
        *,
        reason: str | None = None,
    ) -> None:
        """强制平仓：换仓日 / 模拟结束，对未完结分桶 settle → completed。

        ``reason`` 透传给 ``Investment.settle``；换仓传 ``period_end``，
        样本边界默认 ``simulate_end``。
        """
        as_of = str(as_of or "").strip()
        live = list(self.pending_enter) + list(self.open) + list(self.pending_exit)
        self.pending_enter.clear()
        self.open.clear()
        self.pending_exit.clear()
        for investment in live:
            investment.settle(as_of, bar, reason=reason)
            self.completed.append(investment)

    def investments(self) -> List[Investment]:
        """当前全部 Investment（待进场 / 持仓 / 待出场 / 已完成），供落盘交还。"""
        return [
            *self.pending_enter,
            *self.open,
            *self.pending_exit,
            *self.completed,
        ]

    def buffer_for_persist(self) -> List[Dict[str, Any]]:
        """本 entity 的落盘缓冲行（``Investment`` 对象，由 EnumResultsManager 投影）。"""
        eid = str(self.entity_id or "").strip()
        if not eid:
            return []
        rows: List[Dict[str, Any]] = []
        for investment in self.investments():
            rows.append(
                {
                    "entity_id": eid,
                    "date": str(getattr(investment, "trigger_date", "") or ""),
                    "investment": investment,
                }
            )
        return rows

    @classmethod
    def buffer_many_for_persist(
        cls, trackers: Dict[str, "InvestmentTracker"]
    ) -> List[Dict[str, Any]]:
        """多 entity tracker 的落盘缓冲行。"""
        rows: List[Dict[str, Any]] = []
        for tracker in trackers.values():
            rows.extend(tracker.buffer_for_persist())
        return rows


__all__ = ["InvestmentTracker"]

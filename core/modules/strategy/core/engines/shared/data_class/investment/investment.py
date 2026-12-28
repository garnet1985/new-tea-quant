"""Investment — Opportunity 的模拟生命周期（enumerator / price 共用）。

消费者: scanner, enumerator, price_factor
其它: contracts

本文件:
- Investment: 生命周期反应 API（try_enter / check_targets / try_exit / settle）
  边界: 不自驱 tick；由 InvestmentTracker 按分桶调用；小类型见 ``investment/``
"""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from dataclasses import asdict, dataclass, field, fields
from datetime import datetime
from typing import Any, ClassVar, Dict, List, Optional, Sequence, Tuple, TYPE_CHECKING

from core.modules.strategy.core.engines.shared.data_class.opportunity import (
    Opportunity,
    OpportunityContributor,
    OpportunityMeta,
    StockInfo,
)
from core.modules.strategy.core.helpers.trade_date import (
    trade_date_from_bar,
    trade_date_of,
)
from core.modules.strategy.core.engines.shared.data_class.investment import (
    DEFAULT_TARGET_CHECK_ORDER,
    EnterState,
    ExitReason,
    ExitState,
    ExpirationMode,
    ExtremeState,
    HoldingState,
    InvestmentState,
    InvestmentResult,
    Lifecycle,
    OutcomeState,
    PendingExit,
    PendingExitKind,
    TargetCheckStep,
    TradeSide,
)
from core.modules.strategy.core.engines.shared.services.fill_matcher import (
    DEFAULT_FILL_MATCHER,
    DefaultFillMatcher,
    quote_level_exit,
)
from core.modules.strategy.core.engines.shared.services.hfq_roi import HfqRoi
from core.modules.strategy.core.engines.shared.services.safe_values.safe_bar_value import (
    PriceLayer,
    SafeBarValue,
)

if TYPE_CHECKING:
    from core.modules.strategy.core.engines.shared.services.fill_matcher import FillMatcher
    from core.modules.strategy.core.engines.shared.services.strategy_settings.strategy_settings import (
        StrategySettings,
    )

def _bar_clock(bar: Any) -> str:
    if not isinstance(bar, dict):
        return ""
    return str(bar.get("bar_time") or bar.get("date") or "").strip()


def _same_trade_day(left: Any, right: Any) -> bool:
    a = trade_date_of(left)
    b = trade_date_of(right)
    return bool(a and b and a == b)


@dataclass
class Investment(Opportunity):
    """Extends ``Opportunity`` with simulation state.

    完整生命周期（由 InvestmentTracker 分桶驱动）:
    机会 → ``create_from_opportunity``（``PENDING_TO_ENTER``）
      → ``try_enter``（条件未齐时挂起，如次日 open）
      → ``check_targets``（``OPEN``）
      → ``try_exit``（``PENDING_TO_EXIT``）
      → ``COMPLETE`` / ``settle``

    配置直接挂 ``settings``；市场规则问 ``MarketRules.current()``（创建时 mount）。
    ``market_rules`` 字段仅测试后门覆盖；生产应保持 None。
    """

    runtime_state: InvestmentState = field(default_factory=InvestmentState)
    settings: Optional["StrategySettings"] = None
    market_rules: Any = None  # 测试覆盖；None → MarketRules.current()
    open_dates: Tuple[str, ...] = field(default_factory=tuple)
    status_tags_provider: Any = None
    hook_runtime: Any = None
    fill_matcher: Any = None  # None → DefaultFillMatcher；测试/策略可挂自定义
    # 归一化后的开市日日历（YYYYMMDD）；tick 热路径避免反复 trade_date_of 扫全表
    _open_dates_norm: Optional[Tuple[str, ...]] = field(
        default=None, init=False, repr=False, compare=False
    )

    _TARGET_CHECK_HANDLERS: ClassVar[Dict[TargetCheckStep, str]] = {
        TargetCheckStep.CHECK_STOP_LOSS: "_check_stop_loss",
        TargetCheckStep.CHECK_TAKE_PROFIT: "_check_take_profit",
        TargetCheckStep.CHECK_EXPIRATION: "_check_expiration",
    }

    @property
    def lifecycle(self) -> Lifecycle:
        return self.runtime_state.state

    @lifecycle.setter
    def lifecycle(self, value: Lifecycle) -> None:
        self.runtime_state.state = value

    @property
    def entry(self) -> EnterState:
        return self.runtime_state.entry

    @entry.setter
    def entry(self, value: EnterState) -> None:
        self.runtime_state.entry = value

    @property
    def exit_info(self) -> ExitState:
        return self.runtime_state.exit_info

    @exit_info.setter
    def exit_info(self, value: ExitState) -> None:
        self.runtime_state.exit_info = value

    @property
    def pending_exit(self) -> Optional[PendingExit]:
        return self.runtime_state.pending_exit

    @pending_exit.setter
    def pending_exit(self, value: Optional[PendingExit]) -> None:
        self.runtime_state.pending_exit = value

    @property
    def holding(self) -> HoldingState:
        return self.runtime_state.holding

    @holding.setter
    def holding(self, value: HoldingState) -> None:
        self.runtime_state.holding = value

    @property
    def extreme(self) -> ExtremeState:
        return self.runtime_state.extreme

    @extreme.setter
    def extreme(self, value: ExtremeState) -> None:
        self.runtime_state.extreme = value

    @property
    def outcome(self) -> OutcomeState:
        return self.runtime_state.outcome

    @outcome.setter
    def outcome(self, value: OutcomeState) -> None:
        self.runtime_state.outcome = value

    @property
    def completed_goals(self) -> List[Dict[str, Any]]:
        return self.runtime_state.completed_goals

    @classmethod
    def create_from_opportunity(
        cls,
        opportunity: Opportunity,
        *,
        settings: "StrategySettings",
        open_dates: Sequence[str],
        status_tags_provider: Any = None,
        hook_runtime: Any = None,
    ) -> "Investment":
        """从机会创建 Investment，初始 ``PENDING_TO_ENTER``（尚未成交）。"""
        from core.modules.market_rules import MarketRules

        profile = str(
            MarketRules.resolve_market_id(opportunity.market_id)
        ).strip()
        opportunity.market_id = profile
        opportunity.stamp_status_at_trigger(status_tags_provider=status_tags_provider)
        settings.apply_defaults()
        MarketRules.mount(profile)
        holding = HoldingState()
        expiration = settings.goal.expiration
        if expiration is not None:
            holding.mode = ExpirationMode(expiration.mode)
            holding.window_days = int(expiration.window_days or 0)
        return cls(
            stock=opportunity.stock,
            record_of_today=dict(opportunity.record_of_today),
            trigger_date=str(opportunity.trigger_date or ""),
            trigger_price=float(opportunity.trigger_price or 0.0),
            trigger_price_raw=float(opportunity.trigger_price_raw or 0.0),
            trigger_price_hfq=float(opportunity.trigger_price_hfq or 0.0),
            market_id=profile,
            meta=cls._copy_dataclass(opportunity.meta, OpportunityMeta),
            contributor=cls._copy_dataclass(opportunity.contributor, OpportunityContributor),
            signal_snapshot=dict(opportunity.signal_snapshot),
            metadata=dict(opportunity.metadata),
            settings=settings,
            market_rules=None,
            open_dates=cls._normalize_open_dates(open_dates),
            status_tags_provider=status_tags_provider,
            hook_runtime=hook_runtime,
            runtime_state=InvestmentState(
                state=Lifecycle.PENDING_TO_ENTER,
                holding=holding,
            ),
        )

    def _rules(self) -> Any:
        """生产走挂载规则；测试可注入 ``market_rules``。"""
        if self.market_rules is not None:
            return self.market_rules
        from core.modules.market_rules import MarketRules

        return MarketRules.current()

    def to_dict(self) -> Dict[str, Any]:
        """JSON/CSV-safe export（省略 settings / market_rules 等非序列化依赖）。"""
        payload = Opportunity.to_dict(self)
        rs = self.runtime_state
        state = {
            "state": self.lifecycle.value,
            "entry": asdict(rs.entry),
            "exit_info": asdict(rs.exit_info),
            "holding": asdict(rs.holding),
            "extreme": asdict(rs.extreme),
            "outcome": asdict(rs.outcome),
            "completed_goals": list(self.completed_goals),
            "customized_state": dict(rs.customized_state or {}),
            "triggered_force_exit_tags": list(rs.triggered_force_exit_tags or []),
            "last_bar": rs.last_bar,
            "triggered_stop_loss_ids": list(rs.triggered_stop_loss_ids or []),
            "triggered_take_profit_ids": list(rs.triggered_take_profit_ids or []),
            "remaining_ratio": rs.remaining_ratio,
            "liquidity_share_basis": rs.liquidity_share_basis,
            "protect_loss_active": rs.protect_loss_active,
            "dynamic_loss_active": rs.dynamic_loss_active,
            "dynamic_loss_peak": rs.dynamic_loss_peak,
        }
        if rs.pending_exit is not None:
            state["pending_exit"] = asdict(rs.pending_exit)
        payload.update(
            {
                "lifecycle": self.lifecycle.value,
                "runtime_state": state,
                "entry": asdict(self.entry),
                "exit_info": asdict(self.exit_info),
                "holding": asdict(self.holding),
                "extreme": asdict(self.extreme),
                "outcome": asdict(self.outcome),
                "completed_goals": list(self.completed_goals),
                "target_check_order": [
                    step.value for step in self._resolve_target_check_order()
                ],
            }
        )
        if self.pending_exit is not None:
            payload["pending_exit"] = asdict(self.pending_exit)
        return payload

    def _resolve_target_check_order(self) -> List[TargetCheckStep]:
        if self.settings is not None:
            return list(self.settings.simulation.parsed_target_check_order())
        return list(DEFAULT_TARGET_CHECK_ORDER)

    def try_enter(self, as_of: str, bar: Dict[str, Any]) -> None:
        """``PENDING_TO_ENTER``：先判 abort，再尝试进场。

        - abort（超时 / 漂移 / status / 退市）→ ``COMPLETE``（无成交）
        - 今日能成交 → ``OPEN``
        - 否则继续挂（涨停挡买、未触及限价等）
        """
        if self.lifecycle != Lifecycle.PENDING_TO_ENTER:
            return
        as_of = str(as_of or "").strip()
        abort_reason = self.should_abort_enter(as_of, bar)
        if abort_reason:
            self._abort_enter(as_of, abort_reason)
            self._remember_bar(bar)
            return
        if self._is_able_to_enter(as_of, bar):
            self._apply_enter(as_of, bar)
            self.lifecycle = Lifecycle.OPEN
            self._update_extremes(as_of, bar)
            self._remember_bar(bar)
            return
        # 末日仍未成交：放弃
        if self._pending_wait_exhausted(as_of):
            self._abort_enter(as_of, "pending_enter:max_wait_open_days")
        self._remember_bar(bar)

    def check_targets(self, as_of: str, bar: Dict[str, Any]) -> None:
        """``OPEN``：更新极值/持有，评估 force_exit 与 goals；可能武装 ``PENDING_TO_EXIT`` 或完结。"""
        if self.lifecycle != Lifecycle.OPEN:
            return
        as_of = str(as_of or "").strip()
        self._update_extremes(as_of, bar)
        self._update_holding(as_of)
        self._process_open_exits(as_of, bar, check_force=True)
        self._remember_bar(bar)

    def try_exit(self, as_of: str, bar: Dict[str, Any]) -> None:
        """``PENDING_TO_EXIT``：尝试出场成交。

        持仓归零 → ``COMPLETE``（此时才有胜负 / 加权 ROI）。
        本指令还没卖完（含流动性砍量）→ 继续 ``PENDING_TO_EXIT``。
        本指令卖完但仍有仓 → ``OPEN`` 并同 tick 再评估 goals（不含 force）。
        """
        if self.lifecycle != Lifecycle.PENDING_TO_EXIT:
            return
        as_of = str(as_of or "").strip()
        skip_tradability = self._exit_skips_tradability()
        if self._is_able_to_exit(
            as_of, bar, check_tradability=not skip_tradability
        ):
            filled = self._apply_exit(
                as_of, bar, check_tradability=not skip_tradability
            )
            self._remember_bar(bar)
            if filled:
                self._after_exit_fill(as_of, bar, check_force=False)
            else:
                self.lifecycle = Lifecycle.PENDING_TO_EXIT
            return
        self._remember_bar(bar)

    def _process_open_exits(
        self,
        as_of: str,
        bar: Dict[str, Any],
        *,
        check_force: bool,
    ) -> bool:
        """处理 force_exit / goals；部分平仓后同 tick 再评估。返回是否继续跟踪。"""
        need_exit = self._check_force_exit(as_of, bar) if check_force else False
        for _ in range(8):
            if not need_exit:
                need_exit = self._evaluate_goals(as_of, bar)
            if not need_exit:
                break
            if self.pending_exit is None:
                # action-only（exit_ratio=0）：已标记 stage / 跑 actions，同 tick 继续评估
                need_exit = False
                continue
            if self._should_defer_exit(as_of, bar):
                self._mark_pending_exit_kind(
                    PendingExitKind.NEXT_OPEN_DEFER, armed_as_of=as_of
                )
                self.lifecycle = Lifecycle.PENDING_TO_EXIT
                return True
            skip_tradability = self._exit_skips_tradability()
            if self._is_able_to_exit(
                as_of, bar, check_tradability=not skip_tradability
            ):
                filled = self._apply_exit(
                    as_of, bar, check_tradability=not skip_tradability
                )
                if not filled:
                    self._mark_pending_exit_kind(
                        PendingExitKind.FILL_RETRY, armed_as_of=as_of
                    )
                    self.lifecycle = Lifecycle.PENDING_TO_EXIT
                    return True
                if float(self.runtime_state.remaining_ratio or 0.0) <= 1e-12:
                    self.lifecycle = Lifecycle.COMPLETE
                    return False
                if self._pending_unfilled_ratio() > 1e-12:
                    self.lifecycle = Lifecycle.PENDING_TO_EXIT
                    return True
                self.lifecycle = Lifecycle.OPEN
                need_exit = False
                continue
            self._mark_pending_exit_kind(PendingExitKind.FILL_RETRY, armed_as_of=as_of)
            self.lifecycle = Lifecycle.PENDING_TO_EXIT
            return True
        return True

    def _mark_pending_exit_kind(
        self,
        kind: PendingExitKind,
        *,
        armed_as_of: str = "",
    ) -> None:
        pending = self.pending_exit
        if pending is None:
            return
        pending.kind = kind.value
        if kind == PendingExitKind.NEXT_OPEN_DEFER:
            pending.armed_as_of = str(armed_as_of or "").strip()
        elif not pending.armed_as_of and armed_as_of:
            pending.armed_as_of = str(armed_as_of).strip()

    def _exit_skips_tradability(self) -> bool:
        """退市定价用 ``fill_bar`` 时不做贴板拦截（强平须成交）。"""
        pending = self.pending_exit
        return pending is not None and isinstance(pending.fill_bar, dict) and bool(
            pending.fill_bar
        )

    def _remember_bar(self, bar: Dict[str, Any]) -> None:
        self.runtime_state.last_bar = bar

    def _pending_exit_ratio(self) -> float:
        if self.pending_exit is None:
            return 1.0
        return float(self.pending_exit.exit_ratio)

    def _pending_unfilled_ratio(self) -> float:
        pending = self.pending_exit
        if pending is None:
            return 0.0
        remaining = float(self.runtime_state.remaining_ratio or 0.0)
        leftover = float(getattr(pending, "unfilled_ratio", 0.0) or 0.0)
        if leftover > 1e-12:
            return min(leftover, remaining)
        return min(max(float(pending.exit_ratio or 0.0), 0.0), remaining)

    def _set_pending_exit(
        self,
        *,
        reason: str,
        exit_ratio: float,
        goal_name: str,
        fill_bar: Optional[Dict[str, Any]] = None,
        level_hfq: Optional[float] = None,
        level_down: bool = False,
    ) -> None:
        remaining = float(self.runtime_state.remaining_ratio or 0.0)
        wanted = min(max(float(exit_ratio), 0.0), 1.0, remaining)
        self.pending_exit = PendingExit(
            reason=reason,
            exit_ratio=float(exit_ratio),
            goal_name=goal_name,
            fill_bar=fill_bar,
            unfilled_ratio=wanted,
            level_hfq=level_hfq,
            level_down=bool(level_down),
        )

    def _entry_liquidity_share_basis(self, bar: Dict[str, Any]) -> Optional[float]:
        """入场当日 ``volume × 参与率``；未知量则不按流动性拆段。"""
        if self.settings is None:
            return None
        cap = self.settings.simulation.liquidity.max_shares(SafeBarValue.volume(bar))
        if cap is None or cap <= 0:
            return None
        return float(cap)

    def _liquidity_capped_ratio(self, planned: float, bar: Dict[str, Any]) -> float:
        """把本 bar 可卖比例限制在参与率内；基数是入场当日可参与上限。"""
        planned = max(float(planned), 0.0)
        if planned <= 1e-12 or self.settings is None:
            return 0.0
        liq = self.settings.simulation.liquidity
        cap_shares = liq.max_shares(SafeBarValue.volume(bar))
        if cap_shares is None:
            return planned
        if cap_shares <= 0:
            return 0.0
        basis = float(self.runtime_state.liquidity_share_basis or 0.0)
        if basis <= 0:
            return planned
        if (
            str(liq.participation_on_exceed) == liq.ON_EXCEED_SKIP
            and planned * basis > float(cap_shares) + 1e-9
        ):
            return 0.0
        return min(planned, float(cap_shares) / basis)

    def _after_exit_fill(
        self,
        as_of: str,
        bar: Dict[str, Any],
        *,
        check_force: bool,
    ) -> bool:
        """成交后收口生命周期。True=继续跟踪。"""
        if float(self.runtime_state.remaining_ratio or 0.0) <= 1e-12:
            self.lifecycle = Lifecycle.COMPLETE
            return False
        if self._pending_unfilled_ratio() > 1e-12:
            self.lifecycle = Lifecycle.PENDING_TO_EXIT
            return True
        self.lifecycle = Lifecycle.OPEN
        return self._process_open_exits(as_of, bar, check_force=check_force)

    def _check_force_exit(self, as_of: str, bar: Dict[str, Any]) -> bool:
        """``RiskControl.should_force_exit``；命中则写 ``pending_exit``（先于 goals）。"""
        risk = self.settings.simulation.risk_control
        # demo 默认 force_exit_when=[]：只需退市 meta，不必每 tick 扫 ST periods
        status_tags: Tuple[str, ...] = ()
        if risk.force_exit_when.rules:
            status_tags = self._status_tags(bar)
        decision = risk.should_force_exit(
            entity_id=self._entity_id(),
            trade_date=str(as_of or "").strip(),
            status_tags=status_tags,
            already_triggered=self.runtime_state.triggered_force_exit_tags,
            stock_meta=self._stock_meta_dict(),
        )
        if decision is None:
            return False
        reason = str(decision.reason or "").strip() or "stock_status_risk"
        tag = reason.split(":", 1)[-1] if ":" in reason else reason
        if tag and tag not in self.runtime_state.triggered_force_exit_tags:
            self.runtime_state.triggered_force_exit_tags.append(tag)
        if decision.close_invest:
            exit_ratio = 1.0
        else:
            exit_ratio = float(decision.exit_ratio)
        fill_bar = self._delisted_fill_bar(tag, bar)
        self._set_pending_exit(
            reason=reason,
            exit_ratio=exit_ratio,
            goal_name=reason,
            fill_bar=fill_bar,
        )
        return True

    def _delisted_fill_bar(
        self,
        tag: str,
        bar: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        """退市强平：按 ``delisted_exit_price`` 选择成交 bar。"""
        if tag != "delisted":
            return None
        mode = str(
            self.settings.simulation.delisted_exit_price or "last_tradable_close"
        ).strip().lower()
        if mode == "same_tick_close":
            return None
        prev = self.runtime_state.last_bar
        if isinstance(prev, dict) and prev:
            return prev
        return None

    def _evaluate_goals(self, as_of: str, bar: Dict[str, Any]) -> bool:
        """Settlement 门禁（写死）→ protect/dynamic → ``target_check_order`` 短路。"""
        if not self._check_settlement(as_of):
            return False
        if self._check_protect_loss(as_of, bar):
            return True
        if self._check_dynamic_loss(as_of, bar):
            return True
        for step in self._resolve_target_check_order():
            handler_name = self._TARGET_CHECK_HANDLERS[step]
            if getattr(self, handler_name)(as_of, bar):
                return True
        return False

    def _check_settlement(self, as_of: str) -> bool:
        """Gate: False blocks remaining steps for this bar."""
        if self.lifecycle != Lifecycle.OPEN:
            return True
        entry_date = str(self.entry.date or "").strip()
        if not entry_date:
            return True
        held = self._settlement_days_held(entry_date, as_of, self._normalized_open_dates())
        return self._rules().is_allowed_to_sell(held)

    def _monitor_px(self, bar: Dict[str, Any], *, layer: str = PriceLayer.QFQ) -> float:
        model = str(self.settings.simulation.monitor_price or "close").strip().lower() or "close"
        return SafeBarValue.price_for_model(bar, model, layer=layer)

    def _hfq_basis(self) -> float:
        return float(self.entry.price_hfq or 0.0)

    def _arm_goal_exit(
        self,
        *,
        reason: str,
        exit_ratio: float,
        goal_name: str,
        level_hfq: Optional[float] = None,
        level_down: bool = False,
    ) -> bool:
        self._set_pending_exit(
            reason=reason,
            exit_ratio=float(exit_ratio),
            goal_name=goal_name,
            level_hfq=level_hfq,
            level_down=level_down,
        )
        return True

    def _trigger_goal_stage(
        self,
        *,
        stage: Any,
        stage_id: str,
        triggered: List[str],
        bar: Dict[str, Any],
        reason: str,
        apply_actions: bool,
        as_of: str = "",
        level_hfq: Optional[float] = None,
        level_down: bool = False,
    ) -> bool:
        """标记 stage 已触发；``exit_ratio=0`` 时只跑 actions、不武装 pending exit。"""
        triggered.append(stage_id)
        if apply_actions:
            self._apply_take_profit_actions(stage, bar, as_of)
        exit_ratio = 1.0 if stage.close_invest else float(stage.exit_ratio)
        if exit_ratio <= 0.0:
            return True
        return self._arm_goal_exit(
            reason=reason,
            exit_ratio=exit_ratio,
            goal_name=stage.name,
            level_hfq=level_hfq,
            level_down=level_down,
        )

    def _check_protect_loss(self, as_of: str, bar: Dict[str, Any]) -> bool:
        _ = as_of
        if (
            self.lifecycle != Lifecycle.OPEN
            or not self.runtime_state.protect_loss_active
        ):
            return False
        if str(self.runtime_state.protect_armed_as_of or "") == str(as_of or ""):
            return False
        cfg = self.settings.goal.protect_loss
        if cfg is None:
            return False
        basis = self._hfq_basis()
        low = SafeBarValue.optional_float(bar, "low", layer=PriceLayer.HFQ)
        # 相对收益需 /basis；basis<=0 时本 tick 无法定义，不代表价格非法
        if basis <= 0 or low is None:
            return False
        if not HfqRoi.is_target_hit(basis, low, cfg.ratio):
            return False
        exit_ratio = 1.0 if cfg.close_invest else float(cfg.exit_ratio)
        return self._arm_goal_exit(
            reason=ExitReason.PROTECT_LOSS.value,
            exit_ratio=exit_ratio,
            goal_name=cfg.name,
            level_hfq=HfqRoi.target_price(basis, cfg.ratio),
            level_down=float(cfg.ratio) <= 0,
        )

    def _check_dynamic_loss(self, as_of: str, bar: Dict[str, Any]) -> bool:
        _ = as_of
        if (
            self.lifecycle != Lifecycle.OPEN
            or not self.runtime_state.dynamic_loss_active
        ):
            return False
        if str(self.runtime_state.dynamic_armed_as_of or "") == str(as_of or ""):
            return False
        cfg = self.settings.goal.dynamic_loss
        if cfg is None:
            return False
        high = SafeBarValue.optional_float(bar, "high", layer=PriceLayer.HFQ)
        low = SafeBarValue.optional_float(bar, "low", layer=PriceLayer.HFQ)
        basis = self._hfq_basis()
        peak = self.runtime_state.dynamic_loss_peak
        if peak is None:
            peak = basis
        extreme_hi = self.extreme.highest
        if extreme_hi is not None:
            peak = max(float(peak), float(extreme_hi))
        if high is not None:
            peak = max(float(peak), float(high))
        self.runtime_state.dynamic_loss_peak = peak
        # 回撤需 /peak；peak<=0 时本 tick 无法定义
        if peak <= 0 or low is None:
            return False
        if not HfqRoi.is_target_hit(peak, low, cfg.ratio):
            return False
        exit_ratio = 1.0 if cfg.close_invest else float(cfg.exit_ratio)
        return self._arm_goal_exit(
            reason=ExitReason.DYNAMIC_LOSS.value,
            exit_ratio=exit_ratio,
            goal_name=cfg.name,
            level_hfq=HfqRoi.target_price(peak, cfg.ratio),
            level_down=True,
        )

    def _check_stop_loss(self, as_of: str, bar: Dict[str, Any]) -> bool:
        _ = as_of
        if self.lifecycle != Lifecycle.OPEN:
            return False
        stages = self.settings.goal.stop_loss_stages
        if not stages:
            return False
        basis = self._hfq_basis()
        if basis <= 0:
            return False
        low = SafeBarValue.optional_float(bar, "low", layer=PriceLayer.HFQ)
        if low is None:
            return False
        triggered = self.runtime_state.triggered_stop_loss_ids
        for idx, stage in enumerate(stages):
            stage_id = str(stage.stage_id or f"stop_loss:{idx}:{stage.name}")
            if stage_id in triggered:
                continue
            if stage.custom:
                if not self._custom_goal_triggered(
                    "is_stop_loss",
                    as_of=as_of,
                    bar=bar,
                    custom=str(stage.custom),
                    stage=stage,
                    stage_index=idx,
                    kind="stop_loss",
                ):
                    continue
            else:
                if not HfqRoi.is_target_hit(basis, low, stage.ratio):
                    continue
            level_hfq = None
            level_down = False
            if not stage.custom and stage.ratio is not None:
                level_hfq = HfqRoi.target_price(basis, stage.ratio)
                level_down = True
            return self._trigger_goal_stage(
                stage=stage,
                stage_id=stage_id,
                triggered=triggered,
                bar=bar,
                reason=ExitReason.STOP_LOSS.value,
                apply_actions=False,
                level_hfq=level_hfq,
                level_down=level_down,
            )
        return False

    def _check_take_profit(self, as_of: str, bar: Dict[str, Any]) -> bool:
        _ = as_of
        if self.lifecycle != Lifecycle.OPEN:
            return False
        stages = self.settings.goal.take_profit_stages
        if not stages:
            return False
        basis = self._hfq_basis()
        if basis <= 0:
            return False
        high = SafeBarValue.optional_float(bar, "high", layer=PriceLayer.HFQ)
        if high is None:
            return False
        triggered = self.runtime_state.triggered_take_profit_ids
        for idx, stage in enumerate(stages):
            stage_id = str(stage.stage_id or f"take_profit:{idx}:{stage.name}")
            if stage_id in triggered:
                continue
            if stage.custom:
                if not self._custom_goal_triggered(
                    "is_take_profit",
                    as_of=as_of,
                    bar=bar,
                    custom=str(stage.custom),
                    stage=stage,
                    stage_index=idx,
                    kind="take_profit",
                ):
                    continue
            else:
                if not HfqRoi.is_target_hit(basis, high, stage.ratio):
                    continue
            level_hfq = None
            if not stage.custom and stage.ratio is not None:
                level_hfq = HfqRoi.target_price(basis, stage.ratio)
            return self._trigger_goal_stage(
                stage=stage,
                stage_id=stage_id,
                triggered=triggered,
                bar=bar,
                reason=ExitReason.TAKE_PROFIT.value,
                apply_actions=True,
                as_of=as_of,
                level_hfq=level_hfq,
                level_down=False,
            )
        return False

    def _custom_goal_triggered(
        self,
        method: str,
        *,
        as_of: str,
        bar: Dict[str, Any],
        custom: str,
        stage: Any,
        stage_index: int,
        kind: str,
    ) -> bool:
        """调用 hooks 判定 custom stage；未接线或未 override 时显式失败。"""
        runtime = self.hook_runtime
        if runtime is None:
            raise RuntimeError(
                f"goal.{kind} stage custom={custom!r} 需要 StrategyHooks，"
                "但 Investment 未注入 hook_runtime"
            )
        if not runtime.is_overridden(method):
            raise RuntimeError(
                f"goal.{kind} stage custom={custom!r} 要求 override "
                f"StrategyHooks.{method}"
            )
        ctx, records = self._goal_hook_args(as_of=as_of, bar=bar)
        _ = (stage_index, kind)
        result = runtime.call(method, ctx, records, custom=custom, stage=stage)
        return bool(result)

    def _goal_hook_args(self, *, as_of: str, bar: Dict[str, Any]):
        from core.modules.strategy.core.hooks.hook_params import Records, open_context

        _ = as_of
        entity_id = self._entity_id()
        strategy_key = ""
        if self.hook_runtime is not None:
            strategy_key = str(getattr(self.hook_runtime, "strategy_name", "") or "")
        if not strategy_key:
            strategy_key = str((self.metadata or {}).get("strategy_name") or "").strip()
        try:
            base_key = str(self.settings.data.base_data_key or "").strip()
        except Exception:
            base_key = ""
        ctx = open_context(
            strategy_key=strategy_key,
            settings=self.settings,
            sample_list=[entity_id] if entity_id else [],
            state=self.runtime_state.customized_state,
        )
        records = Records(
            entity_id=entity_id,
            entity_info={"id": entity_id} if entity_id else {},
            items={base_key: [dict(bar)]} if base_key else {},
            base_data_key=base_key,
            position={
                "entry_date": str(self.entry.date or "").strip(),
                "entry_price": float(self.entry.price or 0.0),
                "entry_price_hfq": float(self.entry.price_hfq or 0.0),
                "basis": self._hfq_basis(),
                "remaining_ratio": float(self.runtime_state.remaining_ratio or 0.0),
            },
        )
        return ctx, records
    def _apply_take_profit_actions(
        self, stage: Any, bar: Dict[str, Any], as_of: str
    ) -> None:
        actions = tuple(getattr(stage, "actions", ()) or ())
        for action in actions:
            if action == "set_protect_loss":
                self.runtime_state.protect_loss_active = True
                self.runtime_state.protect_armed_as_of = str(as_of or "")
            elif action == "set_dynamic_loss":
                self.runtime_state.dynamic_loss_active = True
                monitor = self._monitor_px(bar, layer=PriceLayer.HFQ)
                high = SafeBarValue.optional_float(bar, "high", layer=PriceLayer.HFQ)
                peak = monitor
                if high is not None:
                    peak = max(monitor, high)
                prev = self.runtime_state.dynamic_loss_peak
                if prev is not None and prev > 0:
                    peak = max(peak, float(prev))
                self.runtime_state.dynamic_loss_peak = peak
                self.runtime_state.dynamic_armed_as_of = str(as_of or "")

    def _check_expiration(self, as_of: str, bar: Dict[str, Any]) -> bool:
        _ = bar
        if self.lifecycle != Lifecycle.OPEN:
            return False
        if int(self.holding.window_days or 0) <= 0 or self.holding.mode is None:
            return False
        entry_date = str(self.entry.date or "").strip()
        if not entry_date:
            return False
        held = self._holding_days(
            entry_date, as_of, self.holding.mode, self._normalized_open_dates()
        )
        self.holding.days = held
        if held >= int(self.holding.window_days or 0):
            return self._arm_goal_exit(
                reason=ExitReason.EXPIRED.value,
                exit_ratio=1.0,
                goal_name="expiration",
            )
        return False

    def _matcher(self) -> "FillMatcher":
        return self.fill_matcher or DEFAULT_FILL_MATCHER

    def _should_defer_exit(self, as_of: str, bar: Dict[str, Any]) -> bool:
        """True when ``exit_price`` requires a later tick to fill (MVP: ``next_open`` only)."""
        _ = (as_of, bar)
        pending = self.pending_exit
        if pending is not None and pending.level_hfq:
            return False
        kind = str(pending.kind or "") if pending is not None else None
        model = str(self.settings.simulation.exit_price or "close").strip().lower()
        return self._matcher().defer_exit(exit_price_model=model, pending_kind=kind)

    def _pending_exit_fill_model(self) -> str:
        """PENDING_TO_EXIT 成交价模型：next_open_defer → open；否则用配置的 exit_price。"""
        pending = self.pending_exit
        if pending is not None and str(pending.kind or "") == PendingExitKind.NEXT_OPEN_DEFER.value:
            return "open"
        return str(self.settings.simulation.exit_price or "close").strip().lower() or "close"

    def _is_able_to_enter(self, as_of: str, bar: Dict[str, Any]) -> bool:
        """Whether this tick can fill entry per ``enter_price`` (no mutation).

        ``False`` = 今天不成交、继续挂；放弃进场见 ``should_abort_enter``。
        """
        return self._resolve_entry_price(as_of, bar) is not None

    def should_abort_enter(self, as_of: str, bar: Dict[str, Any]) -> Optional[str]:
        """挂单硬取消：退市 / abort_enter_when / 等待超限 / 漂移超限。

        返回 reason 字符串；``None`` = 不 abort（仍可尝试成交或继续挂）。
        """
        if self.lifecycle != Lifecycle.PENDING_TO_ENTER:
            return None
        if self.settings is None:
            return None
        as_of = str(as_of or "").strip()
        policy = self.settings.simulation.risk_control.pending_enter

        stock_meta = self._stock_meta_dict()
        if self._is_delisted_on(stock_meta, as_of):
            return "pending_enter:delisted"

        status_hit = policy.abort_enter_when.match_reason(self._status_tags(bar))
        if status_hit:
            return f"pending_enter:{status_hit}"

        waited = self._pending_wait_open_days(as_of)
        attempts = self._pending_attempts_allowed(policy.max_wait_open_days)
        if waited > attempts:
            return "pending_enter:max_wait_open_days"

        drift_reason = self._pending_drift_abort_reason(as_of, bar)
        if drift_reason:
            return drift_reason
        return None

    def _abort_enter(self, as_of: str, reason: str) -> None:
        """放弃进场 → COMPLETE（无 entry）。"""
        self.lifecycle = Lifecycle.COMPLETE
        self.exit_info = ExitState(
            date=str(as_of or "").strip(),
            reason=str(reason or "pending_enter:abort"),
            ratio=0.0,
        )

    def _pending_attempts_allowed(self, max_wait_open_days: int) -> int:
        """``0`` → 仅 1 次可成交日；``N>0`` → N 个交易日。"""
        n = int(max_wait_open_days)
        return 1 if n <= 0 else n

    def _pending_wait_open_days(self, as_of: str) -> int:
        """自 trigger 次一开市日起，到 as_of（含）已经历的交易日数。"""
        trigger = trade_date_of(self.trigger_date)
        day = trade_date_of(as_of)
        if not trigger or not day or day <= trigger:
            return 0
        dates = self._normalized_open_dates()
        if not dates:
            # 无日历时：至少算 1 个可成交日（as_of > trigger）
            return 1
        # (trigger, day] 内的开市日个数
        return max(0, bisect_right(dates, day) - bisect_right(dates, trigger))

    def _pending_wait_exhausted(self, as_of: str) -> bool:
        if self.settings is None:
            return False
        policy = self.settings.simulation.risk_control.pending_enter
        waited = self._pending_wait_open_days(as_of)
        return waited >= self._pending_attempts_allowed(policy.max_wait_open_days)

    def _pending_drift_abort_reason(
        self, as_of: str, bar: Dict[str, Any]
    ) -> Optional[str]:
        if self.settings is None:
            return None
        policy = self.settings.simulation.risk_control.pending_enter
        if policy.max_entry_drift is None:
            return None
        trigger_px = float(self.trigger_price or 0.0)
        model = str(self.settings.simulation.enter_price or "touch").strip().lower()
        if model in {"open", "close"}:
            return None
        if as_of <= str(self.trigger_date or "").strip():
            return None
        # 漂移百分比需 /|trigger|；trigger=0 时本 tick 无法定义
        if trigger_px == 0:
            return None
        open_px = SafeBarValue.float(bar, "open")
        drift = abs(open_px - trigger_px) / abs(trigger_px)
        if drift <= float(policy.max_entry_drift):
            return None
        # touch：若当日已触及限价，仍按限价成交，不因 open 跳空 abort
        if model == "touch" and self._touch_limit_hit(bar):
            return None
        return "pending_enter:max_entry_drift"

    def _touch_limit_hit(self, bar: Dict[str, Any]) -> bool:
        return DefaultFillMatcher.touch_limit_hit(bar, float(self.trigger_price or 0.0))

    def _stock_meta_dict(self) -> Dict[str, Any]:
        stock = self.stock
        if isinstance(stock, StockInfo):
            return {
                "id": stock.id,
                "delist_date": getattr(stock, "delist_date", "") or "",
                "delisted_date": getattr(stock, "delist_date", "") or "",
            }
        if isinstance(stock, dict):
            return dict(stock)
        return {}

    @staticmethod
    def _is_delisted_on(stock_meta: Optional[Dict[str, Any]], trade_date: str) -> bool:
        if not stock_meta or not trade_date:
            return False
        # 与 ListService 一致：Tushare 等源的 0 / 0.0 视为无退市日
        from core.modules.data_manager import DataManager

        delist = DataManager.normalize_delist_date(
            stock_meta.get("delist_date") or stock_meta.get("delisted_date")
        )
        if not delist:
            return False
        return trade_date >= delist

    def _apply_enter(self, as_of: str, bar: Dict[str, Any]) -> None:
        price = self._resolve_entry_price(as_of, bar)
        if price is None:
            return
        raw_price = self._resolve_entry_price(as_of, bar, layer=PriceLayer.RAW)
        hfq_price = self._resolve_entry_price(as_of, bar, layer=PriceLayer.HFQ)
        at_limit_up, prev_close = self._eval_limit_up(price, bar)
        self.entry = EnterState(
            price=price,
            price_raw=float(raw_price or 0.0),
            price_hfq=float(hfq_price or 0.0),
            date=str(as_of or "").strip(),
            direction=TradeSide.BUY,
            prev_close=prev_close,
            at_limit=at_limit_up,
            bar_volume=SafeBarValue.volume(bar),
        )
        self.runtime_state.liquidity_share_basis = self._entry_liquidity_share_basis(bar)

    def _resolve_entry_price(
        self,
        as_of: str,
        bar: Dict[str, Any],
        *,
        layer: str = PriceLayer.QFQ,
        check_tradability: bool = True,
    ) -> Optional[float]:
        """Entry fill price for this tick, or ``None`` if not ready / blocked.

        ``enter_price``: ``next_open`` | ``touch`` | ``open`` | ``close``。
        ``touch``：限价=``trigger_price``，当日 high/low 触及则成交。
        """
        name = PriceLayer.parse(layer)
        if self.lifecycle != Lifecycle.PENDING_TO_ENTER:
            return None
        model = str(self.settings.simulation.enter_price or "touch").strip().lower()
        price = self._matcher().quote_enter(
            model=model,
            as_of=str(as_of or "").strip(),
            trigger_date=str(self.trigger_date or "").strip(),
            bar=bar,
            trigger_price=float(self.trigger_price or 0.0),
            trigger_price_hfq=float(self.trigger_price_hfq or 0.0),
            layer=name,
        )
        if price is None:
            return None
        if check_tradability and name == PriceLayer.QFQ:
            if self._is_enter_blocked_by_halt(bar):
                return None
            if self._is_enter_blocked_by_limit_up(price, bar):
                return None
        slipped = self.settings.simulation.tradability.slippage.apply_enter(price)
        if name != PriceLayer.QFQ:
            return slipped
        return self._round_to_tick(slipped)

    def _is_able_to_exit(
        self,
        as_of: str,
        bar: Dict[str, Any],
        *,
        price_model: Optional[str] = None,
        check_tradability: bool = True,
    ) -> bool:
        """Whether this tick can fill exit per ``exit_price`` (no mutation)."""
        fill_as_of, fill_bar = self._resolve_exit_fill(as_of, bar)
        return (
            self._resolve_exit_price(
                fill_as_of,
                fill_bar,
                price_model=price_model,
                check_tradability=check_tradability,
            )
            is not None
        )

    def _apply_exit(
        self,
        as_of: str,
        bar: Dict[str, Any],
        *,
        price_model: Optional[str] = None,
        check_tradability: bool = True,
        apply_liquidity: bool = True,
    ) -> bool:
        """Record completed goal from ``pending_exit``. Returns ``True`` if fill applied."""
        fill_as_of, fill_bar = self._resolve_exit_fill(as_of, bar)
        exit_price = self._resolve_exit_price(
            fill_as_of,
            fill_bar,
            price_model=price_model,
            check_tradability=check_tradability,
        )
        if exit_price is None or self.pending_exit is None:
            return False

        # pending.exit_ratio = 相对**初始总仓位**的绝对份额（非相对剩余）
        # close_invest 在配置层会写成 1.0；实际成交不超过当前 remaining
        requested = self._pending_unfilled_ratio()
        if requested <= 0.0:
            return False
        prev_remaining = float(self.runtime_state.remaining_ratio or 0.0)
        if prev_remaining <= 1e-12:
            return False
        planned = min(min(requested, 1.0), prev_remaining)
        if apply_liquidity:
            abs_ratio = self._liquidity_capped_ratio(planned, fill_bar)
        else:
            abs_ratio = planned
        if abs_ratio <= 1e-12:
            return False
        new_remaining = max(0.0, prev_remaining - abs_ratio)
        self.runtime_state.remaining_ratio = new_remaining
        pending = self.pending_exit
        pending.unfilled_ratio = max(0.0, requested - abs_ratio)

        exit_price_raw = self._resolve_exit_price(
            fill_as_of,
            fill_bar,
            price_model=price_model,
            layer=PriceLayer.RAW,
            check_tradability=False,
        )
        exit_price_hfq = self._resolve_exit_price(
            fill_as_of,
            fill_bar,
            price_model=price_model,
            layer=PriceLayer.HFQ,
            check_tradability=False,
        )
        basis_hfq = self._hfq_basis()
        roi = HfqRoi.ratio(basis_hfq, exit_price_hfq)
        profit = HfqRoi.cash_profit(1.0, basis_hfq, roi)
        at_limit_down, exit_prev_close = self._eval_limit_down(exit_price, fill_bar)

        self.completed_goals.append(
            {
                "name": pending.goal_name or pending.reason,
                "date": fill_as_of,
                "price": exit_price,
                "price_raw": float(exit_price_raw or 0.0),
                "price_hfq": float(exit_price_hfq or 0.0),
                "exit_ratio": abs_ratio,
                "profit": profit,
                "weighted_profit": profit * abs_ratio,
                "reason": pending.reason,
                "roi": roi,
            }
        )

        prev_weighted = float(self.outcome.weighted_roi or 0.0)
        self.outcome.weighted_roi = prev_weighted + roi * abs_ratio
        self.outcome.price_return = roi

        if new_remaining <= 1e-12:
            total_abs = sum(
                float(g.get("exit_ratio") or 0.0) for g in self.completed_goals
            )
            self.exit_info = ExitState(
                price=exit_price,
                price_raw=float(exit_price_raw or 0.0),
                price_hfq=float(exit_price_hfq or 0.0),
                date=fill_as_of,
                reason=pending.reason,
                ratio=total_abs if total_abs > 0 else abs_ratio,
                prev_close=exit_prev_close,
                at_limit=at_limit_down,
                bar_volume=SafeBarValue.volume(fill_bar),
            )
            self.outcome.result = (
                InvestmentResult.WIN
                if float(self.outcome.weighted_roi or 0.0) >= 0
                else InvestmentResult.LOSS
            )
            entry_date = str(self.entry.date or "").strip()
            if entry_date and int(self.holding.days or 0) <= 0:
                mode = self.holding.mode or ExpirationMode.OPEN_DAY
                self.holding.days = self._holding_days(
                    entry_date, fill_as_of, mode, self._normalized_open_dates()
                )
                self.holding.last_bar_date = fill_as_of
            self.pending_exit = None
            return True
        if float(pending.unfilled_ratio or 0.0) <= 1e-12:
            self.pending_exit = None
        return True

    def _resolve_exit_fill(
        self,
        as_of: str,
        bar: Dict[str, Any],
    ) -> Tuple[str, Dict[str, Any]]:
        """退市 ``fill_bar`` 覆盖成交日 / 定价 bar。"""
        pending = self.pending_exit
        if pending is not None and isinstance(pending.fill_bar, dict) and pending.fill_bar:
            fill = pending.fill_bar
            day = str(fill.get("date") or "").strip()
            return (day or as_of, fill)
        return as_of, bar

    def _resolve_exit_price(
        self,
        as_of: str,
        bar: Dict[str, Any],
        *,
        price_model: Optional[str] = None,
        layer: str = PriceLayer.QFQ,
        check_tradability: bool = True,
    ) -> Optional[float]:
        """Exit fill price for this tick, or ``None`` if not ready / blocked."""
        name = PriceLayer.parse(layer)
        if self.pending_exit is None:
            return None
        if self.lifecycle not in (Lifecycle.OPEN, Lifecycle.PENDING_TO_EXIT):
            return None

        pending = self.pending_exit
        if price_model is not None:
            model = str(price_model).strip().lower()
        elif self.lifecycle == Lifecycle.PENDING_TO_EXIT:
            model = self._pending_exit_fill_model()
        else:
            model = str(self.settings.simulation.exit_price or "close").strip().lower()

        defer_armed = None
        if str(pending.kind or "").strip().lower() == PendingExitKind.NEXT_OPEN_DEFER.value:
            defer_armed = str(pending.armed_as_of or "").strip() or None

        exit_price = None
        if pending.level_hfq:
            exit_price = quote_level_exit(
                bar,
                float(pending.level_hfq),
                downward=bool(pending.level_down),
                layer=name,
            )
        if exit_price is None:
            exit_price = self._matcher().quote_exit(
                model=model,
                as_of=str(as_of or "").strip(),
                bar=bar,
                defer_armed_as_of=defer_armed,
                layer=name,
            )
        if exit_price is None:
            return None
        if check_tradability and name == PriceLayer.QFQ:
            if self._is_exit_blocked_by_halt(bar):
                return None
            if self._is_exit_blocked_by_limit_down(exit_price, bar):
                return None
        slipped = self.settings.simulation.tradability.slippage.apply_exit(exit_price)
        if name != PriceLayer.QFQ:
            return slipped
        return self._round_to_tick(slipped)

    def settle(
        self,
        as_of: str,
        bar: Dict[str, Any],
        *,
        reason: Optional[str] = None,
    ) -> bool:
        """Force-close unfinished position. Returns ``False`` (stop tracking).

        ``reason`` 默认 ``simulate_end``（样本/回测边界）；换仓周期末应传
        ``period_end``，避免与边界强平混淆。

        ``PENDING_TO_ENTER`` + ``enter_price=next_open`` 且再无下一 tick 时：
        - ``no_next_tick=skip_trade``：放弃进场（COMPLETE，无成交）
        - ``no_next_tick=use_last_close``：用信号日 close 进场，再按给定 reason 强平
        """
        if self.lifecycle == Lifecycle.COMPLETE:
            return False
        as_of = str(as_of or "").strip()
        exit_reason = str(reason or ExitReason.SIMULATE_END.value).strip() or (
            ExitReason.SIMULATE_END.value
        )
        if self.lifecycle == Lifecycle.PENDING_TO_ENTER:
            if not self._apply_no_next_tick_enter(as_of, bar):
                self.lifecycle = Lifecycle.COMPLETE
                return False
        exit_as_of = _bar_clock(bar) or as_of
        if (
            exit_reason == ExitReason.SIMULATE_END.value
            and self.lifecycle == Lifecycle.OPEN
            and _same_trade_day(getattr(self.entry, "date", ""), exit_as_of)
        ):
            return False
        self._set_pending_exit(
            reason=exit_reason,
            exit_ratio=1.0,
            goal_name=exit_reason,
        )
        if self.lifecycle in (Lifecycle.OPEN, Lifecycle.PENDING_TO_EXIT):
            # 强平不受贴板政策拦截；样本边界一次出完，不再按流动性拆段
            self._apply_exit(
                exit_as_of,
                bar,
                price_model="close",
                check_tradability=False,
                apply_liquidity=False,
            )
        self.lifecycle = Lifecycle.COMPLETE
        return False

    def resolve_pending_entry(self, bar: Dict[str, Any]) -> None:
        """样本结束时处理还没进场的单子，不平掉已有持仓。"""
        if self.lifecycle != Lifecycle.PENDING_TO_ENTER:
            return
        as_of = _bar_clock(bar)
        if not as_of or not self._apply_no_next_tick_enter(as_of, bar):
            self.lifecycle = Lifecycle.COMPLETE

    def _apply_no_next_tick_enter(self, as_of: str, bar: Dict[str, Any]) -> bool:
        """样本末尾处理挂起的 ``next_open`` 进场。成功则进入 ``OPEN``。"""
        model = str(self.settings.simulation.enter_price or "touch").strip().lower()
        if model != "next_open":
            return False
        policy = str(self.settings.simulation.tradability.edges.no_next_tick or "skip_trade").strip().lower()
        if policy != "use_last_close":
            return False

        signal_bar = self.record_of_today if isinstance(self.record_of_today, dict) else None
        if not signal_bar:
            signal_bar = bar if isinstance(bar, dict) else {}
        fill_as_of = str(
            (signal_bar.get("date") if isinstance(signal_bar, dict) else None)
            or as_of
            or self.trigger_date
            or ""
        ).strip()
        price = SafeBarValue.price_for_model(signal_bar, "close", layer=PriceLayer.QFQ)
        at_limit_up, prev_close = self._eval_limit_up(price, signal_bar)
        price = self._round_to_tick(
            self.settings.simulation.tradability.slippage.apply_enter(price)
        )
        raw_price = SafeBarValue.price_for_model(signal_bar, "close", layer=PriceLayer.RAW)
        if raw_price > 0:
            raw_price = self.settings.simulation.tradability.slippage.apply_enter(raw_price)
        hfq_price = SafeBarValue.price_for_model(signal_bar, "close", layer=PriceLayer.HFQ)
        if hfq_price > 0:
            hfq_price = self.settings.simulation.tradability.slippage.apply_enter(hfq_price)
        self.entry = EnterState(
            price=price,
            price_raw=float(raw_price or 0.0),
            price_hfq=float(hfq_price or 0.0),
            date=fill_as_of,
            direction=TradeSide.BUY,
            prev_close=prev_close,
            at_limit=at_limit_up,
            bar_volume=SafeBarValue.volume(signal_bar),
        )
        self.runtime_state.liquidity_share_basis = self._entry_liquidity_share_basis(
            signal_bar
        )
        self.lifecycle = Lifecycle.OPEN
        self._update_extremes(fill_as_of, signal_bar)
        self._remember_bar(signal_bar)
        return True

    def _entity_id(self) -> str:
        stock = self.stock
        if isinstance(stock, StockInfo):
            return str(stock.id or "").strip()
        if isinstance(stock, dict):
            return str(stock.get("id") or "").strip()
        return ""

    def _status_tags(self, bar: Dict[str, Any]) -> Tuple[str, ...]:
        """成交日 status tags（ST 等）；无 provider 或无法解析日期时为空。"""
        provider = self.status_tags_provider
        if provider is None:
            return ()
        trade_date = trade_date_from_bar(bar)
        entity_id = self._entity_id()
        if not trade_date or not entity_id:
            return ()
        tags = provider.status_tags_at(entity_id, trade_date)
        if not tags:
            return ()
        return tuple(str(t) for t in tags)

    def _as_of_from_bar(self, bar: Dict[str, Any]) -> str:
        return trade_date_from_bar(bar)

    def _eval_limit_up(
        self, price: float, bar: Dict[str, Any]
    ) -> Tuple[Optional[bool], Optional[float]]:
        """返回 ``(是否一字涨停, prev_close)``；无法判断时 flag 为 None。

        ``price`` 保留给调用方签名兼容，判定看 bar OHLC 是否全日贴涨停价。
        """
        _ = price
        prev = SafeBarValue.optional_float(bar, "pre_close")
        entity_id = self._entity_id()
        # 涨跌停比例带需 /prev；prev 缺失或为 0 时无法判定
        if prev is None or prev == 0 or not entity_id:
            return None, (prev if prev not in (None, 0) else None)
        open_px = SafeBarValue.optional_float(bar, "open")
        high_px = SafeBarValue.optional_float(bar, "high")
        low_px = SafeBarValue.optional_float(bar, "low")
        close_px = SafeBarValue.optional_float(bar, "close")
        if None in (open_px, high_px, low_px, close_px):
            return None, float(prev)
        return (
            bool(
                self._rules().is_one_word_limit_up(
                    float(open_px),
                    float(high_px),
                    float(low_px),
                    float(close_px),
                    float(prev),
                    entity_id,
                    status_tags=self._status_tags(bar),
                    as_of_date=self._as_of_from_bar(bar),
                )
            ),
            float(prev),
        )

    def _eval_limit_down(
        self, price: float, bar: Dict[str, Any]
    ) -> Tuple[Optional[bool], Optional[float]]:
        """返回 ``(是否一字跌停, prev_close)``；无法判断时 flag 为 None。

        ``price`` 保留给调用方签名兼容，判定看 bar OHLC 是否全日贴跌停价。
        """
        _ = price
        prev = SafeBarValue.optional_float(bar, "pre_close")
        entity_id = self._entity_id()
        # 涨跌停比例带需 /prev；prev 缺失或为 0 时无法判定
        if prev is None or prev == 0 or not entity_id:
            return None, (prev if prev not in (None, 0) else None)
        open_px = SafeBarValue.optional_float(bar, "open")
        high_px = SafeBarValue.optional_float(bar, "high")
        low_px = SafeBarValue.optional_float(bar, "low")
        close_px = SafeBarValue.optional_float(bar, "close")
        if None in (open_px, high_px, low_px, close_px):
            return None, float(prev)
        return (
            bool(
                self._rules().is_one_word_limit_down(
                    float(open_px),
                    float(high_px),
                    float(low_px),
                    float(close_px),
                    float(prev),
                    entity_id,
                    status_tags=self._status_tags(bar),
                    as_of_date=self._as_of_from_bar(bar),
                )
            ),
            float(prev),
        )

    def _effective_allow_enter_at_limit_up(self) -> bool:
        override = self.settings.simulation.edges_allow_enter_at_limit_up_override()
        if override is not None:
            return bool(override)
        try:
            return bool(self._rules().allow_enter_at_limit_up())
        except Exception:
            return False

    def _effective_allow_exit_at_limit_down(self) -> bool:
        override = self.settings.simulation.edges_allow_exit_at_limit_down_override()
        if override is not None:
            return bool(override)
        try:
            return bool(self._rules().allow_exit_at_limit_down())
        except Exception:
            return False

    def _is_enter_blocked_by_halt(self, bar: Dict[str, Any]) -> bool:
        entity_id = self._entity_id()
        as_of = self._as_of_from_bar(bar)
        if not entity_id or not as_of:
            return False
        try:
            return not bool(
                self._rules().is_tradable(entity_id, as_of, side="enter")
            )
        except Exception:
            return False

    def _is_exit_blocked_by_halt(self, bar: Dict[str, Any]) -> bool:
        entity_id = self._entity_id()
        as_of = self._as_of_from_bar(bar)
        if not entity_id or not as_of:
            return False
        try:
            return not bool(self._rules().is_tradable(entity_id, as_of, side="exit"))
        except Exception:
            return False

    def _round_to_tick(self, price: float) -> float:
        try:
            return float(self._rules().round_price_to_tick(price))
        except Exception:
            return float(price)

    def _is_enter_blocked_by_limit_up(self, price: float, bar: Dict[str, Any]) -> bool:
        """一字涨停且不允许进场 → True（本 tick 不成交）。

        普通收盘/开盘涨停（盘中有低于涨停价的成交）不拦截。
        """
        if self._effective_allow_enter_at_limit_up():
            return False
        at_limit, _ = self._eval_limit_up(price, bar)
        return bool(at_limit)

    def _is_exit_blocked_by_limit_down(self, price: float, bar: Dict[str, Any]) -> bool:
        """一字跌停且不允许出场 → True（本 tick 不成交）。

        普通收盘跌停（盘中有高于跌停价的成交）不拦截。
        """
        if self._effective_allow_exit_at_limit_down():
            return False
        at_limit, _ = self._eval_limit_down(price, bar)
        return bool(at_limit)

    def _update_extremes(self, as_of: str, bar: Dict[str, Any]) -> None:
        if self.lifecycle != Lifecycle.OPEN:
            return
        basis = self._hfq_basis()
        high = SafeBarValue.optional_float(bar, "high", layer=PriceLayer.HFQ)
        low = SafeBarValue.optional_float(bar, "low", layer=PriceLayer.HFQ)
        close = SafeBarValue.optional_float(bar, "close", layer=PriceLayer.HFQ)
        if high is None:
            high = close
        if low is None:
            low = close
        if high is None or low is None:
            return
        if self.extreme.highest is None or high > self.extreme.highest:
            self.extreme.highest = high
            self.extreme.highest_date = as_of
            self.extreme.highest_return = HfqRoi.ratio(basis, high)
        if self.extreme.lowest is None or low < self.extreme.lowest:
            self.extreme.lowest = low
            self.extreme.lowest_date = as_of
            self.extreme.lowest_return = HfqRoi.ratio(basis, low)

    def _update_holding(self, as_of: str) -> None:
        if self.lifecycle != Lifecycle.OPEN or self.holding.mode is None:
            return
        entry_date = str(self.entry.date or "").strip()
        if not entry_date:
            return
        self.holding.days = self._holding_days(
            entry_date, as_of, self.holding.mode, self._normalized_open_dates()
        )
        self.holding.last_bar_date = as_of
        self.holding.counter_initialized = True

    @staticmethod
    def _copy_dataclass(value: Any, cls: type) -> Any:
        if isinstance(value, cls):
            return cls(**{f.name: getattr(value, f.name) for f in fields(cls)})
        if isinstance(value, dict):
            return cls(**{f.name: value.get(f.name, "") for f in fields(cls)})
        return cls()

    @staticmethod
    def _normalize_open_dates(open_dates: Sequence[str] | None) -> Tuple[str, ...]:
        """开市日 → 有序 ``YYYYMMDD``；热路径只归一化一次。"""
        out: List[str] = []
        for raw in open_dates or ():
            text = str(raw or "").strip()
            if len(text) == 8 and text.isdigit():
                day = text
            else:
                day = trade_date_of(text)
            if day:
                out.append(day)
        return tuple(out)

    def _normalized_open_dates(self) -> Tuple[str, ...]:
        cached = self._open_dates_norm
        if cached is not None:
            return cached
        cached = self._normalize_open_dates(self.open_dates)
        self._open_dates_norm = cached
        self.open_dates = cached
        return cached

    @staticmethod
    def _open_days_inclusive(start_date: str, end_date: str, open_dates: Sequence[str]) -> int:
        """``open_dates`` 须为已归一化的 ``YYYYMMDD`` 有序序列（见 ``_normalize_open_dates``）。"""
        start = trade_date_of(start_date)
        end = trade_date_of(end_date)
        if not start or not end or not open_dates:
            return 0
        if start > end:
            return 0
        start_idx = bisect_left(open_dates, start)
        end_idx = bisect_left(open_dates, end)
        if start_idx >= len(open_dates) or open_dates[start_idx] != start:
            return 0
        if end_idx >= len(open_dates) or open_dates[end_idx] != end:
            return 0
        return end_idx - start_idx + 1

    @classmethod
    def _settlement_days_held(cls, entry_date: str, as_of: str, open_dates: Sequence[str]) -> int:
        """Trading days held for settlement (entry day does not count toward T+N)."""
        inclusive = cls._open_days_inclusive(entry_date, as_of, open_dates)
        return max(inclusive - 1, 0)

    @classmethod
    def _holding_days(
        cls,
        entry_date: str,
        as_of: str,
        mode: ExpirationMode,
        open_dates: Sequence[str],
    ) -> int:
        if mode in (ExpirationMode.OPEN_DAY, ExpirationMode.TRADING_DAY):
            return cls._open_days_inclusive(entry_date, as_of, open_dates)
        try:
            start_dt = datetime.strptime(trade_date_of(entry_date), "%Y%m%d")
            end_dt = datetime.strptime(trade_date_of(as_of), "%Y%m%d")
            return max((end_dt - start_dt).days, 0)
        except ValueError:
            return 0

    def to_opportunity(self) -> Opportunity:
        """投影为 Opportunity，剥离 lifecycle / entry / exit / goals / outcome 等结果字段。

        供 ``select_portfolio_entries`` 等用户钩子使用，避免用结果数据作弊选仓。
        """
        return Opportunity(
            stock=StockInfo.from_dict(self.stock.to_dict()),
            record_of_today=dict(self.record_of_today or {}),
            trigger_date=str(self.trigger_date or ""),
            trigger_price=float(self.trigger_price or 0.0),
            trigger_price_raw=float(self.trigger_price_raw or 0.0),
            trigger_price_hfq=float(self.trigger_price_hfq or 0.0),
            market_id=str(self.market_id or ""),
            meta=self._copy_dataclass(self.meta, OpportunityMeta),
            contributor=self._copy_dataclass(self.contributor, OpportunityContributor),
            signal_snapshot=dict(self.signal_snapshot or {}),
            metadata=dict(self.metadata or {}),
        )



__all__ = [
    "Investment",
]

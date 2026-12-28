"""价格回测 PriceFactorJobExecutor — worker 读枚举结果 + 成交回放落盘。

本文件:
- PriceFactorJobExecutor: RunCallbacks；task 结束写 price entities CSV
  边界: 负责 worker 内回放与 deferred exit；不负责 BE 切 batch、overall 汇总
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from core.modules.backtest_engine.contracts import RunCallbacks
from core.modules.market_rules import MarketRules
from core.modules.strategy.core.engines.shared.enum_result_contract import (
    EnumResult,
    EnumResultsManager,
)
from core.modules.strategy.core.engines.shared.open_book import try_calendar_span
from core.modules.strategy.core.services.artifacts import (
    PriceFactorStore,
    PriceInvestmentRow,
)
from core.modules.strategy.core.engines.price_factor.helpers import (
    axis_from_klines,
    is_new_by_merge_gap,
    load_stock_klines,
    opportunity_axis_gap,
    position_fully_closed,
    retry_deferred_exits,
    trigger_stamp,
)
from core.modules.strategy.core.engines.price_factor.job_builder import PriceFactorJobBuilder
from core.modules.strategy.core.engines.shared.services.hfq_roi import HfqRoi
from core.modules.strategy.core.engines.shared.services.strategy_settings import (
    StrategySettings,
)

logger = logging.getLogger(__name__)

class PriceFactorJobExecutor:
    """价格回测唯一对外钩子面（生命周期 + 日历推进）。

    边界:
    - 负责: 读本 batch 枚举结果；task 结束时按去噪并行规则回放并写 price entities CSV
    - 不负责: BE 调度/切 batch、overall 汇总（ReportManager.finalize）
    - 调用方: PriceFactorPipeline → ``callbacks=PriceFactorJobExecutor.build_run_callbacks()``

    说明:
    - 回放为 event-driven（信任枚举 entry；exit 遇跌停挡板时顺延重试），在
      ``on_task_complete`` 执行；``on_tick`` 暂 noop。
    - 勿为减少日历空转而先加 Timeline 复写；等回放迁到 on_tick 再议（BOUNDARY_NOTES）。
    """

    task_log_label = "price_factor task"

    @classmethod
    def build_run_callbacks(cls) -> RunCallbacks:
        return RunCallbacks(
            on_before_all_tasks_start=cls.on_before_all_tasks_start,
            on_task_start=cls.on_task_start,
            on_task_complete=cls.on_task_complete,
            on_after_all_tasks_complete=cls.on_after_all_tasks_complete,
            on_receive_task_result=cls.on_receive_task_result,
            on_tick=cls.on_tick,
        )

    @classmethod
    def on_before_all_tasks_start(cls, plan: Any, batches: List[Any]) -> None:
        print(
            f"  调度: {len(batches)} batches, "
            f"~{getattr(plan, 'entities_per_job', '?')} entities/job, "
            f"workers={getattr(plan, 'max_workers', '?')}",
            flush=True,
        )

    @classmethod
    def on_task_start(cls, job_context: Any) -> Dict[str, Any]:
        return cls._load_batch_enum_data(job_context)

    @classmethod
    def on_task_complete(cls, job_context: Any) -> None:
        cls._replay_and_save_batch(job_context)

    @classmethod
    def on_after_all_tasks_complete(cls, job_reports: List[Any]) -> None:
        logger.info("price_factor 全部 task 完成：total=%d", len(job_reports))

    @classmethod
    def on_receive_task_result(cls, report: Any, progress: Any) -> None:
        try:
            from core.modules.strategy.core.services.progress import PipelineProgress

            if PipelineProgress.drives_pipeline("price"):
                PipelineProgress.tick_from_run_progress(progress)
        except Exception:
            logger.exception("PipelineProgress tick failed (price_factor)")

        logger.info(
            "price_factor 进度：%s/%s (ok=%s, fail=%s) job_id=%s success=%s",
            progress.finished,
            progress.total,
            progress.ok,
            progress.fail,
            report.job_id,
            report.success,
        )
        if not report.success:
            logger.error(
                "price_factor task 失败：job_id=%s error=%s",
                report.job_id,
                report.error or "Unknown error",
            )

    @classmethod
    def on_tick(cls, job_context: Any, point: str, index: int) -> None:
        # 全日历 day-driven 状态机后续再迁；跌停顺延卖出已在 after_task 事件回放中处理
        _ = (job_context, point, index)

    # ── 私有：加载 / 回放 ──

    @classmethod
    def _load_batch_enum_data(cls, job_context: Any) -> Dict[str, Any]:
        """读本 batch entity 的枚举结果 → ``job_context.init``。"""
        payload = job_context.payload or {}
        meta = PriceFactorJobBuilder.price_factor_meta(payload)
        enum_dir = Path(str(meta.get("enum_output_dir") or "")).expanduser()
        if not enum_dir.is_dir():
            raise FileNotFoundError(f"enum_output_dir 不存在: {enum_dir}")

        entity_ids = cls._entity_ids_from_payload(payload)
        logger.info(
            "%s 加载枚举结果：job_id=%s entities=%d dir=%s",
            cls.task_log_label,
            job_context.job_id,
            len(entity_ids),
            enum_dir,
        )

        manager = EnumResultsManager.at(enum_dir)
        entities: Dict[str, Dict[str, Any]] = {}
        for entity_id in entity_ids:
            entities[entity_id] = {
                "results": manager.results(entity_id),
            }

        return {
            "enum_output_dir": str(enum_dir),
            "price_output_dir": str(meta.get("price_output_dir") or "").strip(),
            "end_date": str(meta.get("end_date") or "").strip(),
            "entities": entities,
        }

    @classmethod
    def _replay_and_save_batch(cls, job_context: Any) -> Dict[str, int]:
        """对本 batch 各 entity 做去噪并行回放并写入 price version ``entities/``。"""
        init = job_context.init or {}
        entities = init.get("entities") or {}
        if not isinstance(entities, dict) or not entities:
            return {"entities": 0, "investments": 0}

        price_output_dir = str(init.get("price_output_dir") or "").strip()
        if not price_output_dir:
            payload = job_context.payload or {}
            meta = PriceFactorJobBuilder.price_factor_meta(payload)
            price_output_dir = str(meta.get("price_output_dir") or "").strip()
        if not price_output_dir:
            raise ValueError("price_output_dir 缺失：无法落盘价格投资记录")

        out_dir = Path(price_output_dir)
        end_date = str(init.get("end_date") or "").strip()
        if not end_date:
            payload = job_context.payload or {}
            meta = PriceFactorJobBuilder.price_factor_meta(payload)
            end_date = str(meta.get("end_date") or "").strip()

        settings_raw = (
            (job_context.payload or {}).get("settings")
            if isinstance(job_context.payload, dict)
            else None
        )
        settings_dict = dict(settings_raw) if isinstance(settings_raw, dict) else {}
        strategy = StrategySettings.from_dict(settings_dict)
        try:
            market_id = MarketRules.resolve_market_id(
                str(settings_dict.get("market_id") or "").strip()
            )
            MarketRules.mount(market_id)
            market_rules = MarketRules.current()
            # is_tradable / 一字板需要停牌与 IPO 窗快照：一次 load 后注入
            from core.modules.strategy.core.helpers.market_rules_providers import (
                install_market_rules_providers_standalone,
            )

            install_market_rules_providers_standalone(
                entity_ids=[str(e) for e in entities.keys()],
                start=strategy.simulation.start_date,
                end=end_date or strategy.simulation.end_date,
            )
        except Exception as exc:
            logger.warning(
                "MarketRules.mount 失败，跌停重试仅信 enum 标记: %s",
                exc,
            )
            market_rules = None

        hook_runtime = None
        strategy_info = (job_context.payload or {}).get("strategy_info")
        if isinstance(strategy_info, dict) and (
            str(strategy_info.get("hooks_module_path") or "").strip()
            or strategy_info.get("hooks_class")
        ):
            from core.modules.strategy.core.hooks.runtime import StrategyHookRuntime

            hook_runtime, err = StrategyHookRuntime.from_strategy_info(
                strategy_info, strategy
            )
            if err:
                logger.warning(
                    "price_factor 加载 hooks 失败，使用默认 opportunity_merge_gap: %s",
                    err.get("error") if isinstance(err, dict) else err,
                )
                hook_runtime = None

        total_inv = 0
        skipped_exit_at_limit = 0
        for entity_id, pack in entities.items():
            if not isinstance(pack, dict):
                continue
            rows = list(pack.get("results") or [])
            price_rows, skip_sell = cls._replay_entity_investments(
                rows,
                entity_id=str(entity_id),
                backtest_end=end_date,
                settings=strategy,
                market_rules=market_rules,
                hook_runtime=hook_runtime,
            )
            store = PriceFactorStore.at(out_dir)
            store.write_investments(str(entity_id), price_rows)
            store.write_goals(
                str(entity_id),
                [
                    goal
                    for row in price_rows
                    for goal in (row.completed_goals or [])
                    if isinstance(goal, dict)
                ],
            )
            total_inv += len(price_rows)
            skipped_exit_at_limit += skip_sell

        logger.info(
            "%s 回放落盘：job_id=%s entities=%d investments=%d "
            "skipped_exit_at_limit=%d → %s",
            cls.task_log_label,
            job_context.job_id,
            len(entities),
            total_inv,
            skipped_exit_at_limit,
            out_dir,
        )
        return {
            "entities": len(entities),
            "investments": total_inv,
            "skipped_exit_at_limit": skipped_exit_at_limit,
        }

    @staticmethod
    def _replay_entity_investments(
        investments: Sequence[EnumResult],
        *,
        entity_id: str = "",
        backtest_end: str = "",
        settings: Optional[StrategySettings] = None,
        market_rules: Any = None,
        load_klines=None,
        hook_runtime: Any = None,
    ) -> Tuple[List[PriceInvestmentRow], int]:
        """单 entity：枚举去噪并行 / 跌停顺延卖出 → PriceInvestmentRow。"""
        strategy = settings or StrategySettings.from_dict({})
        sim = strategy.simulation
        control = sim.risk_control
        allow_enter_at_limit_up = bool(sim.allow_enter_at_limit_up)
        allow_exit_at_limit_down = bool(sim.allow_exit_at_limit_down)
        merge_gap = int(sim.price.opportunity_merge_gap)
        from core.modules.strategy.core.helpers.kline_contract import (
            base_data_key_from_settings,
        )

        data_key = base_data_key_from_settings(strategy)
        base_loader = load_klines or load_stock_klines

        def kline_loader(stock_id: str, *, start_date: str, end_date: str):
            return base_loader(
                stock_id,
                start_date=start_date,
                end_date=end_date,
                data_key=data_key,
            )

        sid = str(entity_id or "").strip()
        enum_rows = [
            item.with_entity_id(sid) if sid and not item.entity_id else item
            for item in investments or ()
        ]
        ordered = sorted(
            enum_rows,
            key=lambda row: (
                trigger_stamp(row),
                str(row.investment_id or "").strip(),
            ),
        )
        end = str(backtest_end or "").strip()
        open_dates = _load_open_dates_for_rows(ordered, end)
        stamps = [trigger_stamp(row) for row in ordered if trigger_stamp(row)]
        axis: List[str] = []
        if len(stamps) >= 2 and sid:
            start_axis = min(stamps)
            end_axis = max([end] + stamps) if end else max(stamps)
            axis = axis_from_klines(
                kline_loader(sid, start_date=start_axis, end_date=end_axis) or []
            )

        out: List[PriceInvestmentRow] = []
        skipped_sell = 0
        previous: Optional[EnumResult] = None
        need_representative = False

        for row in ordered:
            gap = (
                opportunity_axis_gap(trigger_stamp(previous), trigger_stamp(row), axis)
                if previous is not None
                else None
            )
            is_new = _decide_is_new(
                strategy=strategy,
                merge_gap=merge_gap,
                previous=previous,
                row=row,
                gap=gap,
                entity_id=sid,
                hook_runtime=hook_runtime,
            )
            previous = row
            if is_new:
                need_representative = True
            if not need_representative:
                continue
            if control.should_skip_enter(status_tags=row.stock_status_at_trigger):
                continue
            enter_date = str(row.entry_date or "").strip()
            if not enter_date:
                continue
            if row.enter_at_limit is True and not allow_enter_at_limit_up:
                continue
            price_row, extra_skips = _fill_price_investment(
                row=row,
                enter_date=enter_date,
                end=end,
                sid=sid,
                strategy=strategy,
                market_rules=market_rules,
                kline_loader=kline_loader,
                allow_exit_at_limit_down=allow_exit_at_limit_down,
                open_dates=open_dates,
            )
            skipped_sell += extra_skips
            out.append(price_row)
            need_representative = False

        return out, skipped_sell

    @staticmethod
    def _entity_ids_from_payload(payload: Dict[str, Any]) -> List[str]:
        specified = payload.get("entity_specified") or []
        if not isinstance(specified, list):
            raise ValueError("payload.entity_specified 必须是 list")
        out: List[str] = []
        for item in specified:
            if not isinstance(item, dict):
                continue
            entity_id = str(item.get("id") or "").strip()
            if entity_id:
                out.append(entity_id)
        return out


def _decide_is_new(
    *,
    strategy: StrategySettings,
    merge_gap: int,
    previous: Optional[EnumResult],
    row: EnumResult,
    gap: Optional[int],
    entity_id: str,
    hook_runtime: Any,
) -> bool:
    if hook_runtime is None:
        return is_new_by_merge_gap(
            previous_exists=previous is not None,
            gap=gap,
            merge_gap=merge_gap,
        )
    from core.modules.strategy.core.hooks.hook_params import open_context

    sid = str(entity_id or "").strip()
    ctx = open_context(
        strategy_key=str(getattr(hook_runtime, "strategy_name", "") or ""),
        settings=strategy,
        sample_list=[sid] if sid else [],
    )
    return hook_runtime.call(
        "is_new_opportunity",
        ctx,
        previous=previous,
        gap=gap,
    ) is True


def _fill_price_investment(
    *,
    row: EnumResult,
    enter_date: str,
    end: str,
    sid: str,
    strategy: StrategySettings,
    market_rules: Any,
    kline_loader: Any,
    allow_exit_at_limit_down: bool,
    open_dates: Sequence[str] = (),
) -> Tuple[PriceInvestmentRow, int]:
    enter_price = float(row.entry_price or 0.0)
    enter_price_hfq = float(row.entry_price_hfq or 0.0)
    inv_id = str(row.investment_id or "").strip()
    goals = _build_completed_goals(row)
    processed: List[Dict[str, Any]] = []
    skipped_goals: List[Dict[str, Any]] = []
    skipped_sell = 0
    for goal in goals:
        if goal.get("exit_at_limit") is True and not allow_exit_at_limit_down:
            skipped_sell += 1
            skipped_goals.append(goal)
            continue
        processed.append(goal)
    pending = None
    if skipped_goals and not position_fully_closed(processed):
        klines = kline_loader(
            sid,
            start_date=enter_date,
            end_date=end or enter_date,
        )
        processed, pending, defer_skips = retry_deferred_exits(
            enter_price=enter_price,
            enter_price_hfq=enter_price_hfq,
            processed_goals=processed,
            skipped_goals=skipped_goals,
            klines=klines,
            entity_id=sid,
            settings=strategy,
            market_rules=market_rules,
        )
        skipped_sell += int(defer_skips or 0)
    used_deferred = any(bool(goal.get("deferred")) for goal in processed)
    price_row = _to_price_row(
        row=row,
        enter_date=enter_date,
        enter_price=enter_price,
        enter_price_hfq=enter_price_hfq,
        processed=processed,
        pending=pending,
        used_deferred=used_deferred,
        open_dates=open_dates,
    )
    price_row.completed_goals = _processed_goals_to_rows(
        investment_id=inv_id,
        processed=processed,
        enter_price_hfq=enter_price_hfq,
    )
    return price_row, skipped_sell


def _build_completed_goals(row: EnumResult) -> List[Dict[str, Any]]:
    """嵌套 completed_goals；否则退化为单笔 exit。"""
    completed = list(row.completed_goals or ())
    if completed:
        goals: List[Dict[str, Any]] = []
        exit_date = str(row.exit_date or "").strip()
        for g in completed:
            day = str(g.date or "").strip()
            flag: Optional[bool] = None
            if len(completed) == 1 or (exit_date and day == exit_date):
                flag = row.exit_at_limit
            goals.append(
                {
                    "date": day,
                    "exit_date": day,
                    "exit_price": float(g.price or 0.0),
                    "exit_price_hfq": float(g.price_hfq or 0.0),
                    "price_raw": float(g.price_raw or 0.0),
                    "exit_ratio": float(g.exit_ratio or 0.0) or 1.0,
                    "reason": str(g.reason or "").strip(),
                    "goal_name": str(g.name or "").strip(),
                    "profit": float(g.profit or 0.0),
                    "weighted_profit": float(g.weighted_profit or 0.0),
                    "roi": float(g.roi or 0.0),
                    "exit_at_limit": flag,
                }
            )
        return goals

    exit_date = str(row.exit_date or "").strip()
    if not exit_date:
        return []
    reason = str(row.exit_reason or "").strip()
    return [
        {
            "date": exit_date,
            "exit_date": exit_date,
            "exit_price": float(row.exit_price or 0.0),
            "exit_price_hfq": float(row.exit_price_hfq or 0.0),
            "price_raw": float(row.exit_price_raw or 0.0),
            "exit_ratio": 1.0,
            "reason": reason,
            "goal_name": reason or "exit",
            "exit_at_limit": row.exit_at_limit,
        }
    ]


def _goal_date(goal: Dict[str, Any]) -> str:
    return str(goal.get("date") or goal.get("exit_date") or "").strip()


def _load_open_dates_for_rows(rows: Sequence[EnumResult], end: str) -> List[str]:
    from core.modules.strategy.core.helpers.trade_date import (
        load_trade_open_dates,
        trade_date_of,
    )

    days = [trade_date_of(end)]
    for row in rows or ():
        days.append(trade_date_of(getattr(row, "entry_date", "")))
        days.append(trade_date_of(getattr(row, "exit_date", "")))
    days = [day for day in days if day]
    if not days:
        return []
    return load_trade_open_dates(min(days), max(days))


def _trading_holding_days(
    enter_date: str,
    exit_date: str,
    open_dates: Sequence[str],
) -> Optional[int]:
    """入场日到出场日之间的开市日数（含两端）。没有日历则不算。"""
    if not open_dates:
        return None
    from core.modules.strategy.core.engines.shared.data_class.investment.investment import (
        Investment,
    )

    counted = Investment._open_days_inclusive(enter_date, exit_date, open_dates)
    if counted <= 0:
        return None
    return counted


def _processed_goals_to_rows(
    *,
    investment_id: str,
    processed: List[Dict[str, Any]],
    enter_price_hfq: float,
) -> List[Dict[str, Any]]:
    inv_id = str(investment_id or "").strip()
    if not inv_id:
        return []
    out: List[Dict[str, Any]] = []
    for goal in sorted(processed or [], key=_goal_date):
        day = _goal_date(goal)
        if not day:
            continue
        reason = str(goal.get("reason") or "").strip() or "exit"
        name = str(goal.get("goal_name") or "").strip() or reason
        try:
            exit_ratio = float(goal.get("exit_ratio") or 0.0) or 1.0
        except (TypeError, ValueError):
            exit_ratio = 1.0
        try:
            price = float(goal.get("exit_price") or 0.0)
        except (TypeError, ValueError):
            price = 0.0
        try:
            price_hfq = float(goal.get("exit_price_hfq") or 0.0)
        except (TypeError, ValueError):
            price_hfq = 0.0
        try:
            price_raw = float(goal.get("price_raw") or 0.0)
        except (TypeError, ValueError):
            price_raw = 0.0
        try:
            roi = float(goal.get("roi") or 0.0)
        except (TypeError, ValueError):
            roi = 0.0
        try:
            profit = float(goal.get("profit") or 0.0)
        except (TypeError, ValueError):
            profit = 0.0
        try:
            weighted_profit = float(goal.get("weighted_profit") or 0.0)
        except (TypeError, ValueError):
            weighted_profit = 0.0
        if (roi == 0.0 and profit == 0.0) and enter_price_hfq > 0 and price_hfq > 0:
            roi = HfqRoi.ratio(enter_price_hfq, price_hfq)
            profit = HfqRoi.cash_profit(1.0, enter_price_hfq, roi)
            weighted_profit = profit * exit_ratio
        out.append(
            {
                "investment_id": inv_id,
                "goal_name": name,
                "date": day,
                "price": price,
                "price_raw": price_raw,
                "price_hfq": price_hfq,
                "exit_ratio": exit_ratio,
                "profit": profit,
                "weighted_profit": weighted_profit,
                "reason": reason,
                "roi": roi,
            }
        )
    return out


def _aggregate_hfq_roi(processed: List[Dict[str, Any]], enter_price_hfq: float) -> float:
    """跌停顺延后按腿用 hfq 重算加权 ROI。缺合法 hfq 的腿贡献 0。"""
    basis = float(enter_price_hfq or 0.0)
    if not processed or basis <= 0:
        return 0.0
    weighted_profit = 0.0
    ordered = sorted(processed, key=_goal_date)
    for goal in ordered:
        try:
            ratio = float(goal.get("exit_ratio") or 0.0)
        except (TypeError, ValueError):
            ratio = 0.0
        if ratio <= 0:
            continue
        ratio = min(ratio, 1.0)
        try:
            sell_hfq = float(goal.get("exit_price_hfq") or 0.0)
        except (TypeError, ValueError):
            sell_hfq = 0.0
        if sell_hfq <= 0:
            continue
        weighted_profit += HfqRoi.ratio(basis, sell_hfq) * ratio
    return weighted_profit


def _to_price_row(
    *,
    row: EnumResult,
    enter_date: str,
    enter_price: float,
    enter_price_hfq: float,
    processed: List[Dict[str, Any]],
    pending: Any,
    used_deferred: bool,
    open_dates: Sequence[str] = (),
) -> PriceInvestmentRow:
    closed = position_fully_closed(processed)
    if closed:
        last = max(processed, key=_goal_date)
        exit_date = _goal_date(last)
        exit_price = float(last.get("exit_price") or 0.0)
        exit_price_hfq = float(last.get("exit_price_hfq") or 0.0)
        if used_deferred:
            roi = _aggregate_hfq_roi(processed, enter_price_hfq)
        else:
            roi = float(row.weighted_roi or 0.0)
        exit_reason = str(last.get("reason") or row.exit_reason or "").strip()
        lifecycle = "complete"
        if used_deferred:
            result = "win" if roi >= 0 else "loss"
        else:
            result = str(row.result or "").strip()
            if not result:
                result = "win" if roi >= 0 else "loss"
    else:
        exit_date = ""
        exit_price = 0.0
        exit_price_hfq = 0.0
        roi = 0.0
        exit_reason = ""
        lifecycle = "open"
        result = ""

    holding_days = int(row.holding_days or 0)
    holding_trading_days = 0
    mark_date = ""
    mark_price = 0.0
    mark_price_hfq = 0.0
    mark_roi = 0.0
    remaining_ratio = 0.0
    mark_pnl = 0.0
    if closed and exit_date and enter_date:
        computed = try_calendar_span(enter_date, exit_date)
        if computed is not None:
            holding_days = computed
        traded = _trading_holding_days(enter_date, exit_date, open_dates)
        if traded is not None:
            holding_trading_days = traded
    elif enter_date:
        mark_date = str(getattr(row, "mark_date", "") or "").strip()
        mark_price = float(getattr(row, "mark_price", 0.0) or 0.0)
        mark_price_hfq = float(getattr(row, "mark_price_hfq", 0.0) or 0.0)
        mark_roi = float(getattr(row, "mark_roi", 0.0) or 0.0)
        sold = 0.0
        for goal in processed:
            try:
                sold += float(goal.get("exit_ratio") or 0.0)
            except (TypeError, ValueError):
                continue
        remaining_ratio = max(0.0, 1.0 - sold)
        if mark_price_hfq > 0 and enter_price_hfq > 0:
            mark_roi = HfqRoi.ratio(enter_price_hfq, mark_price_hfq)
        mark_pnl = HfqRoi.cash_profit(remaining_ratio, enter_price_hfq, mark_roi)
        if mark_date:
            spanned = try_calendar_span(enter_date, mark_date)
            if spanned is not None:
                holding_days = spanned

    return PriceInvestmentRow(
        opportunity_id=str(row.investment_id or "").strip(),
        enter_date=enter_date,
        enter_price=enter_price,
        enter_price_hfq=enter_price_hfq,
        exit_date=exit_date,
        exit_price=exit_price,
        exit_price_hfq=exit_price_hfq,
        roi=roi,
        holding_days=holding_days,
        holding_trading_days=holding_trading_days,
        exit_reason=exit_reason,
        skip_reason="",
        lifecycle=lifecycle,
        result=result,
        mark_date=mark_date,
        mark_price=mark_price,
        mark_price_hfq=mark_price_hfq,
        mark_roi=mark_roi,
        remaining_ratio=remaining_ratio,
        mark_pnl=mark_pnl,
    )


__all__ = ["PriceFactorJobExecutor"]

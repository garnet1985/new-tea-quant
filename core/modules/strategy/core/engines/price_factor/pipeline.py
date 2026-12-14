"""价格因子 Pipeline — enum 产物 → BE 回放 → price_factor 报告。

本文件:
- PriceFactorPipeline: load_enum_data → window → jobs → BE → ReportManager.finalize
  边界: 负责 price step 编排；不负责指纹缓存、枚举 JSON 加载、tick 回放细节（PriceFactorJobExecutor）
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any, Dict, List, Tuple

from core.modules.backtest_engine import BacktestEngine
from core.modules.strategy.core.services.artifacts import EnumerateStore
from core.modules.strategy.core.engines.price_factor.executor import PriceFactorJobExecutor
from core.modules.strategy.core.engines.price_factor.job_builder import PriceFactorJobBuilder
from core.modules.strategy.core.engines.price_factor.report_manager import ReportManager
from core.modules.strategy.core.engines.price_factor.timeline import resolve_simulation_window
from core.modules.strategy.core.services.progress import PipelineProgress

if TYPE_CHECKING:
    from core.modules.strategy.core.engines.shared.data_class.simulate_session import SimulateSession

_PROGRESS_PIPELINE = "price"


class PriceFactorPipeline:
    """价格因子统一编排入口。"""

    @classmethod
    def run(cls, ctx: "SimulateSession") -> Dict[str, Any]:
        return cls.run_by_steps(ctx)

    @classmethod
    def run_by_steps(cls, ctx: "SimulateSession") -> Dict[str, Any]:
        """按步骤串起各步，返回本 step 的 report dict。"""
        drive = PipelineProgress.drives_pipeline(_PROGRESS_PIPELINE)
        if drive:
            PipelineProgress.enter_step_bound("load")
        data = cls.load_enum_data(ctx)
        start, end = cls.resolve_window(data)
        report = ReportManager.begin(ctx, data, start=start, end=end)
        if drive:
            PipelineProgress.complete_step_bound("load")
            PipelineProgress.enter_step_bound("dispatch")
        jobs = cls.build_jobs(data, report=report, strategy_info=ctx.strategy_info)
        if drive:
            PipelineProgress.complete_step_bound("dispatch")
            PipelineProgress.enter_step_bound("execute")
        run_result = cls.execute_backtest(jobs, start=start, end=end, data=data)
        if drive:
            PipelineProgress.complete_step_bound("execute")
            PipelineProgress.enter_step_bound("report")
        out = report.finalize(run_result, data=data)
        # report 步由 Strategy._run_steps 在归因之后 complete
        return out

    @classmethod
    def load_enum_data(cls, ctx: "SimulateSession") -> EnumerateStore:
        """解析 enum version 目录，加载 runtime + entity_ids（不读枚举结果）。"""
        if ctx.enum_version is None or not str(ctx.enum_version).strip():
            raise ValueError("SimulateSession.enum_version 不能为空")
        version_id = str(ctx.enum_version).strip()
        return EnumerateStore.resolve(
            ctx.strategy_folder, version_id=version_id
        )

    @classmethod
    def resolve_window(cls, data: EnumerateStore) -> Tuple[str, str]:
        """枚举 runtime period → 已 resolve 的 simulation window。"""
        return resolve_simulation_window(data)

    @classmethod
    def build_jobs(
        cls,
        data: EnumerateStore,
        *,
        report: ReportManager,
        strategy_info=None,
    ) -> List[Dict[str, Any]]:
        """组装 BacktestEngine entity_based bundle jobs。"""
        return PriceFactorJobBuilder.build_jobs(
            data, report=report, strategy_info=strategy_info
        )

    @classmethod
    def execute_backtest(
        cls,
        jobs: List[Dict[str, Any]],
        *,
        start: str,
        end: str,
        data: EnumerateStore,
    ) -> Any:
        """BE 自管调度；``start``/``end`` window 必传；钩子仅 ``PriceFactorJobExecutor.build_run_callbacks()``。"""
        if not jobs:
            return None

        strategy_key = str(data.runtime.strategy_key or data.version_id).strip()
        from core.modules.strategy.core.helpers.run_timeline import resolve_run_timeline

        # price 层沿用 enum 窗与落盘 bar_interval（缺省 1d）
        snap = getattr(data.runtime, "settings_snapshot", None)
        raw = dict(getattr(snap, "effective_settings", None) or {}) if snap else {}
        sim = raw.get("simulation") if isinstance(raw.get("simulation"), dict) else {}
        execution = sim.get("execution") if isinstance(sim.get("execution"), dict) else {}
        timeline = resolve_run_timeline(
            start, end, bar_interval=str(execution.get("bar_interval") or "1d")
        )
        return BacktestEngine.entity_based.run(
            jobs=jobs,
            start=start,
            end=end,
            timeline=timeline,
            callbacks=PriceFactorJobExecutor.build_run_callbacks(),
            task_name=f"price_factor_{strategy_key}",
            step_label="价格回测",
        )


__all__ = ["PriceFactorPipeline"]

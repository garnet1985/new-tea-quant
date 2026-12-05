"""Portfolio ReportManager — 三报告稿 + 引擎 artifact。

报告稿（CMD / UI / DB 同一契约）:
- overall_report.json
- entity_list.json
- performance.json

引擎 artifact（非报告正文）:
- runtime_env.json
- trades.json / equity_curve.json
"""
from __future__ import annotations

import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional, TextIO, TYPE_CHECKING

from core.infra.cmd_layout import CmdLayout
from core.infra.project_context import ProjectContext
from core.modules.strategy.core.engines.portfolio.report_manager.daily_mtm import (
    mark_portfolio_equity,
)
from core.modules.strategy.core.engines.portfolio.report_manager.risk_free import (
    load_overnight_risk_free,
)
from core.modules.strategy.core.engines.portfolio.report_manager.entity_list_report import (
    EntityListReport,
    EntityListReportHandle,
)
from core.modules.strategy.core.engines.portfolio.report_manager.overall_report import (
    OverallReport,
    OverallReportHandle,
)
from core.modules.strategy.core.engines.portfolio.report_manager.performance_report import (
    PerformanceReport,
    PerformanceReportHandle,
)
from core.modules.strategy.core.engines.portfolio.report_manager.runtime_env import (
    PortfolioRuntimeEnv,
)
from core.modules.strategy.core.engines.shared.services.report_manager import (
    BaseReportManager,
)
from core.modules.strategy.core.services.artifacts import (
    ENTITY_LIST_FILE,
    OVERALL_REPORT_FILE,
    PERFORMANCE_FILE,
    EnumerateStore,
    PortfolioStore,
)

if TYPE_CHECKING:
    from core.modules.strategy.core.engines.portfolio.simulator import PortfolioSimResult
    from core.modules.strategy.core.engines.shared.data_class.simulate_session import (
        SimulateSession,
    )

@dataclass
class SavedRunArtifacts:
    overall_report_path: Path
    entity_list_path: Path
    performance_path: Path


@dataclass
class ReportManager(BaseReportManager):
    """Portfolio 产物编排。"""

    strategy_key: str = ""
    strategy_path: str = ""
    version_id: Any = ""
    enum_version_id: str = ""
    market_id: str = ""
    # feature.run action：资金层 ``strategy.portfolio``；决策模拟 ``strategy.decision``
    feature_action: str = "strategy.portfolio"
    overall: OverallReportHandle = field(init=False, repr=False)
    entity_list: EntityListReportHandle = field(init=False, repr=False)
    performance: PerformanceReportHandle = field(init=False, repr=False)
    _sim: Any = field(default=None, init=False, repr=False)
    _period: Dict[str, str] = field(default_factory=dict, init=False, repr=False)
    _save_trades: bool = field(default=True, init=False, repr=False)
    _save_equity_curve: bool = field(default=True, init=False, repr=False)
    _elapsed_seconds: float = field(default=0.0, init=False, repr=False)
    _risk_free_overnight: Optional[Dict[str, float]] = field(
        default=None, init=False, repr=False
    )
    _saved_artifacts: Optional[SavedRunArtifacts] = field(
        default=None, init=False, repr=False
    )

    def __post_init__(self) -> None:
        super().__post_init__()
        self.overall = OverallReportHandle(self)
        self.entity_list = EntityListReportHandle(self)
        self.performance = PerformanceReportHandle(self)

    @classmethod
    def begin(
        cls,
        ctx: "SimulateSession",
        data: EnumerateStore,
    ) -> "ReportManager":
        info = ctx.strategy_info
        strategy_key = str(getattr(info, "key", "") or "").strip()
        strategy_path = str(
            getattr(info, "unique_relative_path", "") or getattr(ctx, "strategy_key", "") or ""
        ).strip()
        folder = getattr(ctx, "strategy_folder", None)
        if folder is None:
            resolved = getattr(info, "resolved_folder", None)
            if callable(resolved):
                folder = resolved()
            elif getattr(info, "folder", None) is not None:
                folder = Path(info.folder)
            else:
                folder = ProjectContext.path.coerce_strategy_folder(
                    strategy_path or strategy_key
                )
        if folder is None or not str(folder):
            raise ValueError("strategy_folder 不能为空")

        source_vid = str(data.version_id)
        forced = str(getattr(ctx, "forced_version_id", None) or "").strip()
        store = PortfolioStore.allocate(
            folder,
            strategy_id=strategy_path or strategy_key or str(folder),
            version_id=forced or source_vid,
        )
        output_dir = store.output_dir
        version_id = str(store.version_id)
        from core.modules.market_rules import MarketRules

        market_id = MarketRules.resolve_market_id(
            str(data.runtime.market_id or "").strip()
        )
        runtime = PortfolioRuntimeEnv(
            strategy_key=strategy_key or strategy_path,
            strategy_path=strategy_path,
            version_id=version_id,
            enum_version_id=str(data.version_id),
            enum_output_dir=str(data.output_dir),
            execute_fp=str(ctx.execute_fp or ""),
            env_fp=str(ctx.env_fp or ""),
            period={
                "start_date": data.start_date,
                "end_date": data.end_date,
            },
            entity_ids=list(data.entity_ids),
            market_id=market_id,
        )
        runtime.save(output_dir)
        return cls(
            output_dir=output_dir,
            strategy_key=runtime.strategy_key,
            strategy_path=strategy_path,
            version_id=str(version_id or "").strip(),
            enum_version_id=str(data.version_id),
            market_id=market_id,
        )

    @classmethod
    def from_output_dir(cls, output_dir: Path) -> "ReportManager":
        runtime = PortfolioRuntimeEnv.load(output_dir)
        mgr = cls(
            output_dir=Path(output_dir),
            strategy_key=runtime.strategy_key,
            strategy_path=runtime.strategy_path or runtime.strategy_key,
            version_id=str(runtime.version_id or "").strip(),
            enum_version_id=str(runtime.enum_version_id),
            market_id=_resolve_market_id(runtime.market_id),
        )
        mgr._period = dict(runtime.period or {})
        return mgr

    def summarize(self) -> OverallReportHandle:
        sim = self._sim
        if sim is None:
            raise RuntimeError("portfolio summarize 需要先 finalize(sim)")
        self.performance.build(elapsed_seconds=self._elapsed_seconds)
        self.overall.build_from_sim(sim)
        self.entity_list.build_from_trades(list(sim.trades or []))
        return self.overall

    def save(self) -> SavedRunArtifacts:
        sim = self._sim
        if sim is None:
            raise RuntimeError("portfolio save 需要先 finalize(sim)")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        store = PortfolioStore.at(
            self.output_dir,
            version_id=str(self.version_id),
        )
        if self._save_trades:
            store.write_json("trades", [t.to_dict() for t in sim.trades])
        if self._save_equity_curve:
            store.write_json("equity_curve", list(sim.equity_curve))
        performance_path = self.performance.save()
        overall_report_path = self.overall.save()
        entity_list_path = self.entity_list.save()
        artifacts = SavedRunArtifacts(
            overall_report_path=overall_report_path,
            entity_list_path=entity_list_path,
            performance_path=performance_path,
        )
        self._saved_artifacts = artifacts
        self._trace_feature_run()
        return artifacts

    def _trace_feature_run(self) -> None:
        snap = self.performance._report
        if snap is None:
            return
        mode = "unknown"
        entity_count = 0
        try:
            runtime = PortfolioRuntimeEnv.load(self.output_dir)
            entity_count = len(runtime.entity_ids or [])
            enum_dir = str(runtime.enum_output_dir or "").strip()
            if enum_dir:
                from core.modules.strategy.core.engines.enumerator.common.artifacts.runtime_env import (
                    RuntimeEnv,
                )

                mode = (
                    str(RuntimeEnv.load(Path(enum_dir)).execution_mode or "")
                    .strip()
                    .lower()
                    or "unknown"
                )
        except Exception:
            pass
        success = True
        if self._sim is not None:
            success = bool(getattr(self._sim, "success", True))
        util_avg = None
        util_peak = None
        try:
            from core.modules.strategy.core.engines.portfolio.report_manager.overall_report import (
                OverallReport,
            )

            curves = OverallReport.load(self.output_dir).summary.curves
            util_avg = float(curves.capital_utilization_ratio_pct or 0.0)
            util_peak = float(curves.peak_capital_utilization_ratio_pct or 0.0)
        except Exception:
            pass
        self.trace_feature_run(
            action=str(self.feature_action or "").strip() or "strategy.portfolio",
            key=str(self.strategy_key or ""),
            mode=mode,
            success=success,
            elapsed_seconds=float(snap.elapsed_seconds or 0.0),
            entity_count=int(entity_count),
            capital_utilization_ratio_pct=util_avg,
            peak_capital_utilization_ratio_pct=util_peak,
        )

    def finalize(
        self,
        sim: "PortfolioSimResult",
        *,
        period: Optional[Dict[str, str]] = None,
        save_trades: bool = True,
        save_equity_curve: bool = True,
        present: bool = False,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        started = time.perf_counter()
        period_map = dict(period or {})
        sim = mark_portfolio_equity(
            sim,
            start_date=str(period_map.get("start_date") or ""),
            end_date=str(period_map.get("end_date") or ""),
            market_id=self.market_id,
            load_open_dates=kwargs.pop("load_open_dates", None),
            load_hfq_closes=kwargs.pop("load_hfq_closes", None),
        )
        rf_src = kwargs.pop("load_risk_free_overnight", None)
        start = str(period_map.get("start_date") or "")
        end = str(period_map.get("end_date") or "")
        if rf_src is None:
            self._risk_free_overnight = load_overnight_risk_free(start, end)
        elif callable(rf_src):
            try:
                self._risk_free_overnight = dict(rf_src(start, end) or {})
            except Exception:
                self._risk_free_overnight = {}
        else:
            self._risk_free_overnight = dict(rf_src or {})
        _ = kwargs
        self._sim = sim
        self._period = period_map
        self._save_trades = bool(save_trades)
        self._save_equity_curve = bool(save_equity_curve)
        self.summarize()
        self._elapsed_seconds = float(time.perf_counter() - started)
        self.performance.build(elapsed_seconds=self._elapsed_seconds)
        self.save()
        result = self.to_cache_dict()
        if present:
            self.present()
        return result

    def to_cache_dict(self) -> Dict[str, Any]:
        overall = self.overall.report
        if overall is None:
            overall = OverallReport.load(self.output_dir)
        entity = self.entity_list.report
        if entity is None:
            try:
                entity = EntityListReport.load(self.output_dir)
            except Exception:
                entity = None
        success = True
        if self._sim is not None:
            success = bool(getattr(self._sim, "success", True))
        payload = overall.to_ui_dict()
        payload["success"] = success
        payload["output_dir"] = str(self.output_dir)
        payload["summary"] = overall.summary.to_dict()
        if entity is not None:
            payload["stockRows"] = entity.to_ui_rows()
        # 逐笔投资表：trades.json → capitalMetrics.tradeEvents（与 BFF hydrate 同源）
        try:
            from core.modules.strategy.core.engines.portfolio.report_manager.event_timeline import (
                build_portfolio_event_timeline,
            )

            metrics = payload.get("capitalMetrics")
            initial = 0.0
            if isinstance(metrics, dict):
                try:
                    initial = float(metrics.get("initialCapital") or 0.0)
                except (TypeError, ValueError):
                    initial = 0.0
            timeline = build_portfolio_event_timeline(
                Path(self.output_dir),
                initial_capital=initial,
            )
            if timeline and isinstance(metrics, dict):
                payload["capitalMetrics"] = {**metrics, **timeline}
        except Exception:
            pass
        return payload

    def present(self, stream: Optional[TextIO] = None) -> None:
        out = stream or sys.stdout
        icon = CmdLayout.icon.get
        OverallReport.load(self.output_dir).present(stream=out)
        EntityListReport.load(self.output_dir).present(stream=out)
        try:
            PerformanceReport.load(self.output_dir).present(stream=out)
        except Exception:
            CmdLayout.title.print_h2(f"{icon('clock')} 性能", stream=out)
            print(f"{icon('warning')} 缺少 {PERFORMANCE_FILE}", file=out, flush=True)
        print(f"{icon('info')} 产物: {self.output_dir}", file=out, flush=True)
        CmdLayout.text.print_indent(
            f"reports: {OVERALL_REPORT_FILE}, {ENTITY_LIST_FILE}, {PERFORMANCE_FILE}",
            stream=out,
        )


def _resolve_market_id(raw: Any) -> str:
    from core.modules.market_rules import MarketRules

    return MarketRules.resolve_market_id(str(raw or "").strip())


__all__ = ["ReportManager", "SavedRunArtifacts"]

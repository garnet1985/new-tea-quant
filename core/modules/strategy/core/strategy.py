"""Strategy 模块 Facade — scan / enumerate / price / portfolio / decision / simulate / discovery。

本文件:
- Strategy: 对外 API（扫描委托 ScannerPipeline；simulate 指纹→磁盘 registry→Pipeline）
  边界: 负责公开入口与 simulate 跨 step 编排；scan 领域逻辑在 ScannerPipeline
  决策者不是 SimulateKind，不进指纹缓存；挂在已有 enum version 下
- BackTestPipelines: SimulateKind → Pipeline 懒加载映射
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Tuple, Type, Union, TextIO

from .enums import SimulateKind
from .services.discovery import DiscoveryService
from .services.entity_loader.global_entity_loader import (
    GlobalEntityCache,
)
from .services.entity_loader.sample_list_resolver import SampleListResolver
from .engines.shared.data_class.simulate_session import SimulateSession
from .engines.shared.services.strategy_settings.strategy_settings import (
    StrategySettings,
)
from .services.fingerprint import (
    FingerprintCalculator,
)
from .services.artifacts import SimulationVersionStore

logger = logging.getLogger(__name__)


class BackTestPipelines:
    """SimulateKind → Pipeline 懒加载映射。

    边界: 负责按 kind 解析 Pipeline 类；不负责 run / 缓存 / 指纹。
    """

    @classmethod
    def __class_getitem__(cls, kind: SimulateKind) -> Type[Any]:
        if kind == SimulateKind.ENUMERATE:
            from .engines.enumerator import EnumeratorPipeline

            return EnumeratorPipeline
        if kind == SimulateKind.PRICE_FACTOR:
            from .engines.price_factor import PriceFactorPipeline

            return PriceFactorPipeline
        if kind == SimulateKind.PORTFOLIO:
            from .engines.portfolio import PortfolioPipeline

            return PortfolioPipeline
        raise NotImplementedError(f"Pipeline for {kind!r} 尚未接入")


class Strategy:
    """策略模块 Facade。

    模拟编排：算指纹 → 查磁盘 registry → miss 则 resolve steps（必要时先 enum）
    → 每步 Pipeline.run 后写 registry + effective_settings。
    """

    @staticmethod
    def scan(
        key_or_id: Optional[str] = None,
        *,
        demo: bool = False,
    ) -> Dict[str, Any]:
        """执行机会扫描（委托 ``ScannerPipeline.scan``）。"""
        from core.modules.strategy.core.engines.scanner import ScannerPipeline

        return ScannerPipeline.scan(key_or_id, demo=demo)

    @staticmethod
    def scan_page_context() -> Dict[str, Any]:
        """扫描页上下文（数据截止日 / demo 锚点日）。"""
        from .engines.scanner.pipeline import ScannerPipeline

        return ScannerPipeline.page_context()

    @staticmethod
    def scan_readiness(key_or_id: str, *, demo: bool = False) -> Dict[str, Any]:
        """工作台扫描就绪态（能否开扫、已有落盘报告）。"""
        from .engines.scanner.pipeline import ScannerPipeline

        return ScannerPipeline.readiness(key_or_id, demo=demo)

    @staticmethod
    def scan_default_demo() -> bool:
        """默认档：pro 为严格，其余为演示。"""
        from .engines.scanner.pipeline import ScannerPipeline

        return ScannerPipeline.default_demo()

    @staticmethod
    def scan_block_reason(*, demo: bool = False) -> str:
        """没有日 K 时两种模式都拒绝；严格再看数据是否对齐。"""
        from .engines.scanner.pipeline import ScannerPipeline

        return ScannerPipeline.block_reason(demo=demo)

    @staticmethod
    def scan_run(
        key_or_id: str,
        *,
        progress_id: str,
        demo: bool = False,
        force: bool = False,
        run_post_process: bool = True,
    ) -> None:
        """工作台一次扫描：写 ``ScanProgress``，再跑 ``ScannerPipeline.run``。"""
        from core.modules.data_manager import DataManager

        from .engines.scanner.pipeline import ScannerPipeline
        from .engines.scanner.report_manager import ReportManager
        from .engines.shared.services.strategy_settings.strategy_settings import (
            StrategySettings,
        )
        from .services.artifacts.store import ArtifactStore
        from .services.progress.scan_progress import ScanProgress

        name = str(key_or_id or "").strip()
        jid = str(progress_id or "").strip()
        prog = ScanProgress.for_job(name, jid)
        prog.mark_running()
        try:
            info, err = ScannerPipeline.resolve_one(name)
            if err or info is None:
                raise ValueError(err or "无法解析策略")

            path_key = ScannerPipeline.strategy_key(info, name)
            folder = ScannerPipeline.strategy_folder(info)
            data_mgr = DataManager(is_verbose=False)
            settings = StrategySettings.from_dict(dict(info.settings or {}))
            settings.apply_defaults()
            ScannerPipeline.apply_scan_mode(settings, demo=bool(demo))

            block = ScannerPipeline.block_reason(demo=bool(demo), data_manager=data_mgr)
            if block:
                raise ValueError(block)

            def _on_progress(payload: Dict[str, Any]) -> None:
                prog.tick(payload)

            report = ScannerPipeline.run(
                info,
                settings,
                force=bool(force),
                run_post_process=bool(run_post_process),
                on_progress=_on_progress,
                data_manager=data_mgr,
            )
            opportunities: List[Any] = []
            if isinstance(report, dict):
                report.setdefault("strategy_key", path_key)
                scan_date = str(report.get("date") or "").strip()
                if scan_date:
                    store = ArtifactStore.scan_at(folder, scan_date)
                    opportunities = ReportManager.load_opportunities(store)
            prog.complete(
                report if isinstance(report, dict) else {},
                opportunities=opportunities,
            )
        except Exception as exc:
            logger.exception(
                "Scanner run failed progress_id=%s strategy=%s", jid, name
            )
            prog.fail(str(exc))
            raise

    @staticmethod
    def enumerate(
        key_or_id: str,
        ignore_cache: bool = False,
        runtime_settings: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """对单个策略运行枚举器（先查缓存，再进 EnumeratorPipeline）。"""
        return Strategy.simulate(
            key_or_id,
            kind=SimulateKind.ENUMERATE,
            ignore_cache=ignore_cache,
            runtime_settings=runtime_settings,
        )

    @staticmethod
    def price_factor(
        key_or_id: str,
        ignore_cache: bool = False,
        runtime_settings: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """价格因子回测（依赖机会盘点产物）。"""
        return Strategy.simulate(
            key_or_id,
            kind=SimulateKind.PRICE_FACTOR,
            ignore_cache=ignore_cache,
            runtime_settings=runtime_settings,
        )

    @staticmethod
    def portfolio(
        key_or_id: str,
        ignore_cache: bool = False,
        runtime_settings: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """资金/组合回测（依赖上游产物）。"""
        return Strategy.simulate(
            key_or_id,
            kind=SimulateKind.PORTFOLIO,
            ignore_cache=ignore_cache,
            runtime_settings=runtime_settings,
        )

    @staticmethod
    def decision_open(
        key_or_id: str,
        *,
        version_id: Optional[str] = None,
        session_id: Optional[str] = None,
        new_session: bool = False,
    ):
        """打开或续上一局决策者（须已有 enum version）。"""
        from .engines.decision_maker import DecisionEngine

        return DecisionEngine.open(
            key_or_id,
            version_id=version_id,
            session_id=session_id,
            new_session=new_session,
        )

    @staticmethod
    def decision_list(
        key_or_id: str,
        *,
        version_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """列出当前 settings 命中 version（或指定 version）下的决策者会话。"""
        from .engines.decision_maker import DecisionEngine

        return DecisionEngine.list_sessions(key_or_id, version_id=version_id)

    @staticmethod
    def decision_delete(
        key_or_id: str,
        session_id: str,
        *,
        version_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """删除一局决策者存档（进行中 / 已完成均可）。"""
        from .engines.decision_maker import DecisionEngine

        return DecisionEngine.delete_session(
            key_or_id, session_id, version_id=version_id
        )

    @staticmethod
    def decision_repl(
        key_or_id: str,
        *,
        version_id: Optional[str] = None,
        session_id: Optional[str] = None,
        new_session: bool = False,
    ) -> int:
        """进入决策者命令行 SQL 模式。"""
        from .engines.decision_maker.repl import DecisionRepl

        engine = Strategy.decision_open(
            key_or_id,
            version_id=version_id,
            session_id=session_id,
            new_session=new_session,
        )
        return DecisionRepl(engine).run()

    @staticmethod
    def simulate(
        key_or_id: str,
        *,
        kind: Union[SimulateKind, str] = SimulateKind.ENUMERATE,
        ignore_cache: bool = False,
        runtime_settings: Optional[Dict[str, Any]] = None,
        version_id: Optional[str] = None,
        upstream_version_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """统一模拟入口：枚举 / 价格 / 资金。

        ``version_id``：归因副本写入指定号（如 ``5-1``）；普通回测勿传，由指纹分配主号。
        ``upstream_version_id``：价格或组合对照时，机会盘点产物读这个号，只重跑本层。

        缓存与指纹流程（磁盘单轨）::

            1. 计算 execute_fp / env_fp
            2. 扫 ``simulations/meta.json`` registry；step 产物存在则命中
            3. 未命中：price/portfolio 先按指纹找 enum vid；无则先 enum 再本 step
            4. 每步完成后 ``SimulationVersionStore.record_step_complete``
        """
        from core.infra.project_context import ProjectContext
        from core.infra.project_context.core.base_data import NO_BASE_DATA

        if not ProjectContext.has_base_data():
            raise ValueError(NO_BASE_DATA)

        strategy_info = DiscoveryService.find_strategy(key_or_id)
        if strategy_info is None:
            raise ValueError(f"当前策略不存在或未启用: {key_or_id}")

        step = (
            kind
            if isinstance(kind, SimulateKind)
            else SimulateKind(str(kind).strip().lower())
        )
        if step == SimulateKind.FULL:
            raise ValueError("simulate(kind=full) 暂不支持")

        _stock_rows = GlobalEntityCache.load_stock_rows()
        stock_list = [
            str(row.get("id")).strip() for row in _stock_rows if row.get("id")
        ]
        stock_rows = {
            str(row.get("id")).strip(): row for row in _stock_rows if row.get("id")
        }
        latest_completed_trading_date = (
            GlobalEntityCache.get_latest_completed_trading_date()
        )
        merged, _diff = FingerprintCalculator.merge_settings(
            strategy_info, runtime_settings
        )
        usable = StrategySettings.to_usable(merged)
        entity_ids = SampleListResolver.resolve(
            strategy_info,
            usable,
            universe=stock_list,
        )
        fp_res = FingerprintCalculator.calculate_fingerprints(
            strategy_info,
            runtime_settings,
            entity_ids=entity_ids,
        )

        ctx = SimulateSession.create(
            strategy_info=strategy_info,
            fp_res=fp_res,
            kind=step,
            seed_entity_cache=False,
        )
        forced = str(version_id or "").strip()
        upstream = str(upstream_version_id or "").strip()
        if upstream and step not in (
            SimulateKind.PRICE_FACTOR,
            SimulateKind.PORTFOLIO,
        ):
            raise ValueError("upstream_version_id 只用于价格层或组合层")
        if forced:
            ctx.forced_version_id = forced
            if not upstream:
                ctx.enum_version = forced
        if upstream:
            ctx.enum_version = upstream
            if not ctx.forced_version_id:
                ctx.forced_version_id = upstream
            ctx.steps = [step]
        cache_key = ctx.strategy_key or key_or_id

        strategy_folder = DiscoveryService.resolve_strategy_folder(key_or_id)

        if not ignore_cache:
            if forced:
                cached = SimulationVersionStore.get_cache_by_version_id(
                    strategy_folder, forced, ctx.kind
                )
            else:
                cached = SimulationVersionStore.get_cache(
                    strategy_folder,
                    fp_res,
                    ctx.kind,
                )
            if cached:
                logger.info(
                    "simulate cache hit: kind=%s strategy=%s",
                    ctx.kind.value,
                    cache_key,
                )
                payload = Strategy._attach_version_id(dict(cached), ctx.kind)
                payload["cache_hit"] = True
                Strategy._index_attribution_group(
                    strategy_folder,
                    fp_res,
                    payload.get("version_id"),
                )
                Strategy._prune_stale_envs(key_or_id, fp_res.env_fp)
                return payload
            logger.info(
                "simulate cache miss: kind=%s strategy=%s",
                ctx.kind.value,
                cache_key,
            )
        else:
            logger.info(
                "simulate ignore_cache: kind=%s strategy=%s",
                ctx.kind.value,
                cache_key,
            )

        ctx.prepare_entity_cache(
            stock_list=list(fp_res.entity_ids),
            latest_completed_trading_date=latest_completed_trading_date,
            stock_rows=stock_rows,
        )
        if not upstream:
            Strategy._resolve_steps(ctx, ignore_cache=ignore_cache)
        ctx.validate_for_run()
        payload = Strategy._run_steps(
            ctx,
            strategy_folder=strategy_folder,
            ignore_cache=ignore_cache,
        )
        if isinstance(payload, dict):
            payload["cache_hit"] = False
        return payload

    @staticmethod
    def _resolve_simulation_output_dir_candidates(
        strategy_key: str,
        *,
        step: str,
        slot: Optional[Dict[str, Any]] = None,
        workbench_version: int = 0,
    ) -> List[Path]:
        from .enums import WorkbenchStep
        from .services.artifacts import ArtifactStore

        sn = str(strategy_key or "").strip()
        if not sn:
            return []

        slot = slot if isinstance(slot, dict) else {}
        workbench_step = WorkbenchStep.parse(step)
        kind = workbench_step.to_simulate_kind()
        folder = Strategy.resolve_folder(sn)
        root = ArtifactStore.simulations_root(folder)
        step_dir = ArtifactStore.step_dir_name(kind)

        names: List[str] = []
        out_d = str(slot.get("output_dir") or "").strip()
        if out_d:
            names.append(out_d)
        vid = slot.get("version_id")
        if vid is not None:
            text = str(vid).strip().lstrip("vV")
            if text:
                names.append(text)
        if workbench_version > 0:
            names.append(str(int(workbench_version)))

        seen: set[str] = set()
        out: List[Path] = []
        for name in names:
            if not name or name in seen:
                continue
            seen.add(name)
            path = Path(name)
            if not path.is_absolute():
                path = root / name / step_dir
            out.append(path)
        return out

    @staticmethod
    def _resolve_steps(ctx: SimulateSession, *, ignore_cache: bool = False) -> None:
        """按目标 kind + 指纹是否已有机会盘点产物，写入 ctx.steps / ctx.enum_version。

        ``ignore_cache`` 只表示强制重做 **本步**（跳过本步磁盘命中），**不**自动打穿上游。
        price / portfolio 的依赖 enum：指纹能对上就复用；对不上才前置 enumerate。
        """
        from .engines.enumerator import EnumeratorPipeline

        step = ctx.kind
        if step == SimulateKind.ENUMERATE:
            ctx.steps = [SimulateKind.ENUMERATE]
            ctx.enum_version = None
            return

        enum_version = EnumeratorPipeline.find_output_version_via_fps(ctx)
        if enum_version:
            logger.info(
                "reuse enum version via fingerprints: %s (strategy=%s%s)",
                enum_version,
                ctx.strategy_key,
                ", force_step" if ignore_cache else "",
            )
            ctx.steps = [step]
            ctx.enum_version = enum_version
            return

        logger.info(
            "enum version missing for fingerprints; will run enumerate then %s",
            step.value,
        )
        ctx.steps = [SimulateKind.ENUMERATE, step]
        ctx.enum_version = None

    @staticmethod
    def _run_steps(
        ctx: SimulateSession,
        *,
        strategy_folder: Union[str, Path],
        ignore_cache: bool = False,
    ) -> Dict[str, Any]:
        """依次执行 Pipeline；每步完成后更新磁盘 registry。"""
        from .services.artifacts import ArtifactStore
        from .services.artifacts.version_meta import VersionMetaStore
        from .services.progress import PipelineProgress

        consolidated: Dict[str, Any] = {}
        folder = Path(strategy_folder)
        root = ArtifactStore.simulations_root(folder)
        execute_settings = StrategySettings.extract_execute_settings(
            ctx.effective_settings
        )
        full_settings = dict(ctx.effective_settings.raw_settings or {})
        try:
            period = ctx.effective_settings.resolve_period()
            start_date = str(period.start_date or "")
            end_date = str(period.end_date or "")
        except Exception:
            start_date = ""
            end_date = ""
        for step in ctx.steps:
            output_vid = str(ctx.forced_version_id or "").strip()
            source_vid = str(ctx.enum_version or "").strip()
            if (
                step in (SimulateKind.PRICE_FACTOR, SimulateKind.PORTFOLIO)
                and output_vid
                and source_vid
                and output_vid != source_vid
            ):
                vid = output_vid
            else:
                vid = source_vid
            if not vid:
                vid = str(
                    VersionMetaStore.find_version_by_fingerprints(
                        root,
                        str(ctx.execute_fp or ""),
                        str(ctx.env_fp or ""),
                    )
                    or ""
                ).strip()
            # D18：真正复写已跑步时先作废下游，避免旧报告撒谎
            if vid and VersionMetaStore.step_status(root, vid, step) == "ok":
                VersionMetaStore.clear_downstream_steps(root, vid, step)
                ArtifactStore.clear_cache()
            step_res = BackTestPipelines[step].run(ctx)
            consolidated[step.value] = step_res
            if step == SimulateKind.ENUMERATE:
                version_id = step_res.get("version_id")
                if version_id:
                    ctx.enum_version = str(version_id)

            if step_res.get("version_id") and step_res.get("output_dir"):
                SimulationVersionStore.record_step_complete(
                    folder,
                    version_id=str(step_res.get("version_id")),
                    fps=ctx.fp_res,
                    kind=step,
                    full_settings=full_settings,
                    effective_settings=execute_settings,
                    entity_ids=list(ctx.entity_ids or []),
                    start_date=start_date,
                    end_date=end_date,
                )

            # 仅本层回测管线收尾；战役归因绑定 attribute 时勿误关 report 步
            if PipelineProgress.drives_pipeline(step.value):
                PipelineProgress.complete_step_bound("report")

            logger.info(
                "simulate step complete: kind=%s strategy=%s version_id=%s",
                step.value,
                ctx.strategy_key,
                step_res.get("version_id"),
            )
        payload = Strategy._attach_version_id(consolidated, ctx.kind)
        Strategy._index_attribution_group(
            folder,
            ctx.fp_res,
            payload.get("version_id"),
            start_date=start_date,
            end_date=end_date,
            entity_ids=list(ctx.entity_ids or []),
        )
        Strategy._prune_stale_envs(ctx.strategy_key or str(folder), ctx.env_fp)
        return payload

    @staticmethod
    def _prune_stale_envs(key_or_id: str, env_fp: str) -> None:
        from .services.artifacts import ArtifactRetention

        fp = str(env_fp or "").strip()
        if not fp:
            return
        try:
            ArtifactRetention.prune_simulation_results(key_or_id, env_fp=fp)
        except Exception:
            logger.exception("prune stale simulation envs failed")

    @staticmethod
    def _index_attribution_group(
        strategy_folder: Union[str, Path],
        fp_res: Any,
        version_id: Any,
        *,
        start_date: str = "",
        end_date: str = "",
        entity_ids: Optional[List[str]] = None,
    ) -> None:
        """平时 Run 把 version 记进 attribution group（不另开回测）。"""
        vid = str(version_id or "").strip()
        if not vid or fp_res is None:
            return
        env_fp = str(getattr(fp_res, "env_fp", "") or "").strip()
        if not env_fp:
            return
        if not start_date or not end_date:
            settings = getattr(fp_res, "effective_settings", None)
            if settings is not None:
                try:
                    period = settings.resolve_period()
                    start_date = start_date or str(period.start_date or "")
                    end_date = end_date or str(period.end_date or "")
                except Exception:
                    pass
        if entity_ids is None:
            entity_ids = list(getattr(fp_res, "entity_ids", None) or [])
        try:
            from core.infra.project_context import ProjectContext
            from .engines.analyzer.steps.campaign.persist import AttributionGroupStore

            root = ProjectContext.path.get_strategy_attribution_directory(
                Path(strategy_folder)
            )
            AttributionGroupStore.record_version(
                root,
                env_fp,
                vid,
                start_date=start_date,
                end_date=end_date,
                entity_ids=entity_ids,
            )
        except Exception:
            logger.warning(
                "attribution group index skipped: version=%s",
                vid,
                exc_info=True,
            )

    @staticmethod
    def _attach_version_id(
        payload: Dict[str, Any],
        kind: SimulateKind,
    ) -> Dict[str, Any]:
        """把 step 槽里的 ``version_id`` 提到顶层，cache hit / miss 同一形状。"""
        primary = payload.get(kind.value)
        if isinstance(primary, dict):
            vid = str(primary.get("version_id") or "").strip()
            if vid:
                payload["version_id"] = vid
        return payload

    @staticmethod
    def latest_completed_trading_date() -> str:
        """系统最新已收盘交易日（供 calculation 默认 end_date 等）。"""
        from .services.entity_loader.global_entity_loader import GlobalEntityCache

        return GlobalEntityCache.load_latest_completed_trading_date()

    @staticmethod
    def _to_info_dict(info: Any) -> Dict[str, Any]:
        folder = info.resolved_folder() if hasattr(info, "resolved_folder") else info.folder
        hooks_class = getattr(info, "hooks_class", None)
        hooks_name = ""
        if hooks_class is not None:
            try:
                hooks_name = str(getattr(hooks_class, "__name__", "") or "")
            except Exception:
                hooks_name = ""
        from core.infra.locale import (
            resolve_localized,
        )

        return {
            "relative_path": info.unique_relative_path,
            "unique_relative_path": info.unique_relative_path,
            "key": info.key,
            "is_enabled": bool(getattr(info, "is_enabled", False)),
            "display_name": info.display_name,
            "folder": str(folder),
            "settings": resolve_localized(info.settings),
            "hooks_class_name": hooks_name,
        }

    @staticmethod
    def list_strategies(*, strategies_root: Optional[str] = None) -> List[str]:
        """返回已发现策略 id（unique_relative_path）列表。

        ``strategies_root`` 预留；当前始终使用 ProjectContext 策略根目录。
        """
        _ = strategies_root
        return [d["unique_relative_path"] for d in Strategy.list_strategy_infos()]

    @staticmethod
    def list_enabled_strategies(*, strategies_root: Optional[str] = None) -> List[str]:
        """返回启用策略 id（unique_relative_path）列表。"""
        _ = strategies_root
        return [
            d["unique_relative_path"]
            for d in Strategy.list_strategy_infos(enabled_only=True)
        ]

    @staticmethod
    def list_enabled_keys() -> List[str]:
        """已启用策略的 ``meta.key`` 列表（CLI 提示用）。"""
        return [
            str(d["key"])
            for d in Strategy.list_strategy_infos(enabled_only=True)
            if d.get("key")
        ]

    @staticmethod
    def list_strategy_infos(*, enabled_only: bool = False) -> List[Dict[str, Any]]:
        """返回策略元数据列表（一次 discovery，供清理/目录类调用方批量使用）。"""
        strategies = (
            DiscoveryService.get_enabled_strategies()
            if enabled_only
            else DiscoveryService.discover_strategies()
        )
        return [Strategy._to_info_dict(info) for info in strategies]

    @staticmethod
    def find(
        key_or_id: str,
        *,
        enabled_only: bool = False,
    ) -> Optional[Dict[str, Any]]:
        """按 ``meta.key`` 或相对路径查找；未命中返回 ``None``。"""
        needle = str(key_or_id or "").strip()
        if not needle:
            return None
        for info in Strategy.list_strategy_infos(enabled_only=enabled_only):
            if needle in (
                str(info.get("key") or "").strip(),
                str(info.get("unique_relative_path") or "").strip(),
                str(info.get("relative_path") or "").strip(),
            ):
                return info
        return None

    @staticmethod
    def get_strategy_info(
        key_or_id: str,
        *,
        strategies_root: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """返回策略元数据（认 key / 相对路径）；不存在时返回 None。

        与 ``find(..., enabled_only=False)`` 相同；身份参数统一为 ``key_or_id``。
        """
        _ = strategies_root
        return Strategy.find(key_or_id, enabled_only=False)

    @staticmethod
    def resolve(key_or_id: str) -> str:
        """``meta.key`` 或 path → 稳定身份 ``meta.key``（缺 key 时回落 path）。

        用于 DB / 进度 / UI 身份。磁盘定位请用 ``resolve_path`` / ``resolve_folder``。
        不存在则 ``FileNotFoundError``。
        """
        return DiscoveryService.resolve_strategy_key(key_or_id)

    @staticmethod
    def resolve_path(key_or_id: str) -> str:
        """``meta.key`` 或 path → userspace 相对 path（含未启用）。不存在则 ``FileNotFoundError``。"""
        return DiscoveryService.resolve_strategy_path(key_or_id)

    @staticmethod
    def resolve_folder(key_or_id: str) -> Path:
        """``meta.key`` / path → 绝对策略目录（未入库时回落 coerce）。"""
        return DiscoveryService.resolve_strategy_folder(key_or_id)

    @staticmethod
    def load_price_entity_investments(version_dir: Path, entity_id: str):
        """读取 price_factor version 下单实体 investments CSV。"""
        from .services.artifacts import PriceFactorStore

        return PriceFactorStore.at(version_dir).investments(entity_id)

    @staticmethod
    def price_overall_report_path(version_dir: Path) -> Path:
        """price_factor version 目录下 ``overall_report.json`` 路径。"""
        from .services.artifacts import PriceFactorStore

        return PriceFactorStore.at(version_dir).file("overall_report")

    @staticmethod
    def resolve_simulation_output_dirs(
        strategy_key: str,
        *,
        step: str,
        slot: Optional[Dict[str, Any]] = None,
        workbench_version: int = 0,
    ) -> List[Path]:
        """Absolute version-dir candidates for enum / price / portfolio."""
        return Strategy._resolve_simulation_output_dir_candidates(
            strategy_key,
            step=step,
            slot=slot,
            workbench_version=workbench_version,
        )

    @staticmethod
    def present_report(
        kind: Union[SimulateKind, str],
        output_dir: Union[str, Path],
        *,
        stream: Optional[TextIO] = None,
    ) -> None:
        """从 ``output_dir`` 展示 enum / price / portfolio 终局摘要（CLI 入口）。"""
        if isinstance(kind, SimulateKind):
            key = kind
        else:
            key = SimulateKind(str(kind or "").strip().lower())
        path = Path(output_dir)
        if key is SimulateKind.ENUMERATE:
            from .engines.enumerator.common.report_manager import ReportManager
        elif key is SimulateKind.PRICE_FACTOR:
            from .engines.price_factor.report_manager import ReportManager
        elif key is SimulateKind.PORTFOLIO:
            from .engines.portfolio.report_manager import ReportManager
        else:
            raise ValueError(f"unsupported present_report kind: {kind!r}")
        ReportManager.from_output_dir(path).present(stream=stream)

    @staticmethod
    def attribute_enumerate(
        key_or_id: Union[str, Path],
        *,
        ignore_cache: bool = False,
    ) -> Dict[str, Any]:
        """机会盘点层归因（CLI ``sea``）。须已有主 version；对照格写 ``{vid}-attr{n}`` 副本。"""
        from .engines.analyzer import Analyzer

        return Analyzer.attribute_enumerate(key_or_id, ignore_cache=ignore_cache)

    @staticmethod
    def attribute_price(
        key_or_id: Union[str, Path],
        *,
        ignore_cache: bool = False,
    ) -> Dict[str, Any]:
        """价格层归因（CLI ``spa``）。"""
        from .engines.analyzer import Analyzer

        return Analyzer.attribute_price(key_or_id, ignore_cache=ignore_cache)

    @staticmethod
    def attribute_portfolio(
        key_or_id: Union[str, Path],
        *,
        ignore_cache: bool = False,
    ) -> Dict[str, Any]:
        """组合层归因（CLI ``soa``）。"""
        from .engines.analyzer import Analyzer

        return Analyzer.attribute_portfolio(key_or_id, ignore_cache=ignore_cache)

    @staticmethod
    def present_campaign(
        report: Union[Dict[str, Any], str, Path],
        *,
        stream: Optional[TextIO] = None,
    ) -> None:
        """展示战役报告（内存返回体或层目录）。"""
        from .engines.analyzer import Analyzer

        Analyzer.CampaignPresenter.load(report).present(stream=stream)

    @staticmethod
    def rolling(
        key_or_id: Union[str, Path],
        *,
        ignore_cache: bool = False,
    ) -> Dict[str, Any]:
        """读 rolling.py，把窗口挂到当前主 version 上并写出对照报告。"""
        from core.infra.project_context import ProjectContext
        from core.infra.project_context.core.base_data import NO_BASE_DATA
        from .engines.rolling.pipeline import RollingPipeline

        if not ProjectContext.has_base_data():
            raise ValueError(NO_BASE_DATA)

        return RollingPipeline.run(key_or_id, ignore_cache=ignore_cache)

    @staticmethod
    def present_rolling(
        report: Union[Dict[str, Any], str, Path],
        *,
        stream: Optional[TextIO] = None,
    ) -> None:
        """展示滚动对照（内存返回体或主 version 下的 ``rolling/`` 目录）。"""
        from .engines.rolling.present import RollingPresenter

        RollingPresenter.load(report).present(stream=stream)

    @staticmethod
    def _analyze_version_id(
        folder: Path,
        version: Optional[Union[int, str]],
    ) -> str:
        from .helpers.version_id import WorkbenchVersionId
        from .services.artifacts import ArtifactStore

        if version is not None:
            if isinstance(version, bool):
                raise ValueError(f"无效 version: {version!r}")
            if isinstance(version, int):
                if version <= 0:
                    raise ValueError(f"无效 version: {version}")
                return str(version)
            parsed = WorkbenchVersionId.parse(version)
            if parsed is None:
                raise ValueError(f"无效 version: {version}")
            return str(parsed)
        for sim_kind in (
            SimulateKind.PORTFOLIO,
            SimulateKind.PRICE_FACTOR,
            SimulateKind.ENUMERATE,
        ):
            store = ArtifactStore.latest(folder, kind=sim_kind)
            if store is not None:
                return str(store.version_id)
        raise FileNotFoundError(f"没有可分析的回测产物: {folder}")

    @staticmethod
    def _analyze_kind(
        folder: Path,
        version_id: str,
        kind: Optional[Union[SimulateKind, str]],
    ) -> SimulateKind:
        from .services.artifacts import ArtifactStore

        if kind is not None:
            if isinstance(kind, SimulateKind):
                return kind
            return SimulateKind(str(kind).strip().lower())
        root = ArtifactStore.simulations_root(folder)
        for sim_kind in (
            SimulateKind.PORTFOLIO,
            SimulateKind.PRICE_FACTOR,
            SimulateKind.ENUMERATE,
        ):
            step_dir = root / str(version_id) / ArtifactStore.step_dir_name(sim_kind)
            if step_dir.is_dir():
                return sim_kind
        raise FileNotFoundError(f"version {version_id} 没有可分析的步骤目录")

    @staticmethod
    def is_valid_path(relative_path: str) -> bool:
        """脚手架路径段是否机器可读（ASCII 标识符段）。"""
        from .services.discovery.path_rules import StrategyPathRules

        return StrategyPathRules.is_machine_readable_path(relative_path)

    @staticmethod
    def prune_simulation_results(
        key_or_id: str,
        *,
        env_fp: str,
        max_stale_envs: Optional[int] = None,
    ) -> Dict[str, Any]:
        """按过时 ``env_fp`` 整组清理策略 ``results/simulations/``。

        当前环境整组保留。上限默认读 ``data.json`` retention。
        """
        from .services.artifacts import ArtifactRetention

        return ArtifactRetention.prune_simulation_results(
            key_or_id, env_fp=env_fp, max_stale_envs=max_stale_envs
        )

    @staticmethod
    def prune_scan_results(
        key_or_id: str,
        *,
        max_versions: Optional[int] = None,
    ) -> Dict[str, Any]:
        """按 retention 清理策略 ``results/scan/`` 旧日期版本。"""
        from .services.artifacts import ArtifactRetention

        return ArtifactRetention.prune_scan_results(
            key_or_id, max_versions=max_versions
        )

    @staticmethod
    def delete_simulation_version(
        key_or_id: str,
        version: Union[int, str],
    ) -> Dict[str, Any]:
        """删除一个主 version，以及挂在它身上的归因副本、滚动窗口和归因组。

        不改 ``settings.py``。``version`` 接受 ``3`` / ``v3``。
        """
        from .helpers.version_id import WorkbenchVersionId
        from .services.artifacts import ArtifactRetention

        if isinstance(version, int):
            sid = version if version > 0 else None
        else:
            sid = WorkbenchVersionId.parse(str(version))
        if sid is None:
            return {
                "ok": False,
                "error": "version_id 无效",
                "deleted": False,
            }
        out = ArtifactRetention.clear_by_version(key_or_id, sid)
        if out.get("ok"):
            from core.infra.project_context import ProjectContext
            from core.modules.strategy.core.engines.analyzer.steps.campaign.persist.groups import (
                AttributionGroupStore,
            )
            from core.modules.strategy.core.services.discovery import DiscoveryService

            folder = DiscoveryService.resolve_strategy_folder(key_or_id)
            attr_root = ProjectContext.path.get_strategy_attribution_directory(folder)
            AttributionGroupStore.delete_for_version(attr_root, str(sid))
        return out

    @staticmethod
    def export_package(
        target: str,
        *,
        output_path: Optional[str] = None,
    ) -> int:
        """导出策略包（bundle / 单实体语法同 CLI）；返回进程退出码。"""
        from .services.package import PackageCli

        return PackageCli.run_export(target, output_path=output_path)

    @staticmethod
    def import_package(
        package_path: str,
        *,
        force: bool = False,
        skip_existing: bool = False,
        dry_run: bool = False,
    ) -> int:
        """导入策略 bundle；返回进程退出码。"""
        from .services.package import PackageCli

        return PackageCli.run_strategy_bundle_import(
            package_path,
            force=force,
            skip_existing=skip_existing,
            dry_run=dry_run,
        )

    @staticmethod
    def export_package_zip(
        key_or_name: str,
        *,
        scope: str = "bundle",
    ) -> tuple:
        """导出 zip 字节与文件名（BFF 下载）；``scope`` = bundle | strategy。"""
        from .services import package as pkg

        name = Strategy.resolve_path(key_or_name)
        scope_norm = str(scope or "bundle").strip().lower() or "bundle"
        if scope_norm == "bundle":
            _manifest, payload = pkg.export_strategy_bundle(name)
            filename = pkg.bundle_filename(name)
        elif scope_norm == "strategy":
            _manifest, payload = pkg.export_single_entity("strategy", name)
            filename = pkg.single_entity_filename("strategy", name)
        else:
            raise ValueError(f"无效 scope={scope_norm!r}；可选 bundle | strategy")
        if isinstance(payload, (bytes, bytearray)):
            data = bytes(payload)
        else:
            data = Path(payload).read_bytes()
        return data, filename

    @staticmethod
    def preview_package_import(blob: bytes, policy: Any) -> Dict[str, Any]:
        """预览策略 bundle 导入。"""
        from .services import package as pkg

        return pkg.preview_strategy_bundle_import(blob, policy=policy)

    @staticmethod
    def import_package_blob(blob: bytes, policy: Any) -> Any:
        """执行策略 bundle 导入（bytes）。"""
        from .services import package as pkg

        return pkg.import_strategy_bundle(blob, policy)

    # --- 跨模块进度 / hooks（agent / BFF 勿 deep-import core.services）---

    @staticmethod
    def get_pipeline_progress(
        strategy_key: str,
        pipeline_id: str,
        *,
        apply_stale: bool = True,
    ) -> Optional[Dict[str, Any]]:
        """读取工作台回测 / 归因 / 滚动进度文档。"""
        from .services.progress import PipelineProgress

        return PipelineProgress.get(
            strategy_key, pipeline_id, apply_stale=apply_stale
        )

    @staticmethod
    def get_scan_progress(strategy_key: str, job_id: str) -> Optional[Dict[str, Any]]:
        """读取扫描任务进度 DTO。"""
        from .services.progress import ScanProgress

        return ScanProgress.get_poll_dto(strategy_key, job_id)

    @staticmethod
    def seed_pipeline_progress(
        strategy_key: str,
        pipeline_id: str,
        *,
        pipeline_name: str,
        pipeline_description: str | None = None,
    ) -> None:
        """登记一条管道进度（启动类任务用）。"""
        from .services.progress import PipelineProgress

        desc = pipeline_description
        if desc is None:
            desc = PipelineProgress.pipeline_description(pipeline_name)
        PipelineProgress.seed(
            strategy_key,
            pipeline_id,
            pipeline_name=pipeline_name,
            pipeline_description=desc,
        )

    @staticmethod
    def bind_pipeline_progress(strategy_key: str, pipeline_id: str):
        """绑定当前线程的管道进度上下文（``with`` 使用）。"""
        from .services.progress import PipelineProgress

        return PipelineProgress.bind(strategy_key, pipeline_id)

    @staticmethod
    def load_pipeline_progress(strategy_key: str, pipeline_id: str):
        """加载已有管道进度实例（可 ``fail`` / 读状态）。"""
        from .services.progress import PipelineProgress

        return PipelineProgress.load(strategy_key, pipeline_id)

    @staticmethod
    def pipeline_progress_description(pipeline_name: str) -> str:
        from .services.progress import PipelineProgress

        return PipelineProgress.pipeline_description(pipeline_name)

    @staticmethod
    def attribute_pipeline_name() -> str:
        from .services.progress import ATTRIBUTE_PIPELINE

        return ATTRIBUTE_PIPELINE

    @staticmethod
    def rolling_pipeline_name() -> str:
        from .services.progress import ROLLING_PIPELINE

        return ROLLING_PIPELINE

    @staticmethod
    def seed_scan_progress(
        strategy_key: str,
        job_id: str,
        *,
        demo: bool = False,
        force: bool = False,
        run_post_process: bool = True,
    ) -> None:
        from .services.progress import ScanProgress

        ScanProgress.for_job(strategy_key, job_id).seed(
            demo=demo, force=force, run_post_process=run_post_process
        )

    @staticmethod
    def fail_scan_progress(strategy_key: str, job_id: str, message: str) -> None:
        from .services.progress import ScanProgress

        ScanProgress.for_job(strategy_key, job_id).fail(str(message))

    @staticmethod
    def load_hooks_class(strategy_folder: Path, strategy_key: str):
        """加载 ``strategy.py`` 中的 ``StrategyHooks`` 子类；失败返回 ``None``。"""
        from .services.discovery.hooks_loader import StrategyHooksLoader

        return StrategyHooksLoader.load_hooks_class(
            Path(strategy_folder), str(strategy_key)
        )

    # --- userspace 制品用例（CLI / agent 薄封装；实现在 artifact_ops）---

    @staticmethod
    def scaffold_from_template(raw_path: str) -> Dict[str, Any]:
        """从 ``_template/empty_strategy`` 新建策略目录并写入 meta.key。"""
        from .services.artifact_ops import StrategyArtifactOps

        return StrategyArtifactOps.scaffold_from_template(raw_path)

    @staticmethod
    def apply_settings_patch(
        *,
        key: str,
        strategy_py: str = "",
        settings_py: str = "",
        attribution_py: str = "",
    ) -> Dict[str, Any]:
        """覆盖策略制品文件（合并 settings 默认块）。"""
        from .services.artifact_ops import StrategyArtifactOps

        return StrategyArtifactOps.apply_settings_patch(
            key=key,
            strategy_py=strategy_py,
            settings_py=settings_py,
            attribution_py=attribution_py,
        )

    @staticmethod
    def set_enabled(key_or_id: str, enabled: bool) -> Dict[str, Any]:
        """改写 ``settings.py`` 的 ``is_enabled``（经 ModuleManager typed 写路径）。"""
        name = str(key_or_id or "").strip()
        if not name:
            raise ValueError("strategy key 不能为空")
        from core.infra.module_manager import ModuleManager
        from core.modules.strategy.manager_bridge import KIND, wire_module_manager

        wire_module_manager()
        # 解析成稳定 meta.key
        info = Strategy.find(name, enabled_only=False)
        key = str((info or {}).get("key") or name).strip()
        ModuleManager.set_enabled(ModuleManager.typed_name(KIND, key), bool(enabled))
        updated = Strategy.find(key, enabled_only=False)
        if updated is None:
            raise ValueError(f"写入后无法加载策略: {key}")
        return updated

    @staticmethod
    def validate_artifact(*, key: str) -> Dict[str, Any]:
        """校验策略 settings / hooks；不启动回测。"""
        from .services.artifact_ops import StrategyArtifactOps

        return StrategyArtifactOps.validate_artifact(key=key)

    @staticmethod
    def write_user_rolling(*, key: str, rolling_py: str) -> Dict[str, Any]:
        """覆盖策略目录 ``rolling.py``。"""
        from .services.artifact_ops import StrategyArtifactOps

        return StrategyArtifactOps.write_rolling(key=key, rolling_py=rolling_py)

    @staticmethod
    def validate_user_rolling(*, key: str) -> Dict[str, Any]:
        """校验 ``rolling.py`` 窗口列表；不跑批。"""
        from .services.artifact_ops import StrategyArtifactOps

        return StrategyArtifactOps.validate_rolling(key=key)

    @staticmethod
    def probe_rolling_readiness(key_or_id: str) -> Dict[str, Any]:
        """滚动对照按钮就绪态（能否开跑、是否已有报告）。"""
        from .engines.rolling.readiness import probe

        return probe(key_or_id)

    @staticmethod
    def rolling_report_path(key_or_id: str):
        """当前主 version 的滚动报告路径；未完成主回测时抛 ``FileNotFoundError``。"""
        from pathlib import Path

        from .engines.rolling.readiness import report_path_for

        return Path(report_path_for(key_or_id))

    @staticmethod
    def read_rolling_report(*, key: str) -> Dict[str, Any]:
        """读当前主 version 的 ``rolling/report.json`` 摘要。"""
        import json

        name = str(key or "").strip()
        if not name:
            return {"ok": False, "error": "key 不能为空"}
        try:
            path = Strategy.rolling_report_path(name)
            payload = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError as exc:
            return {"ok": False, "key": name, "error": str(exc)}
        except Exception as exc:
            return {"ok": False, "key": name, "error": f"无法读取滚动报告: {exc}"}
        if not isinstance(payload, dict):
            return {"ok": False, "key": name, "error": "滚动报告格式无效"}
        return {
            "ok": True,
            "key": name,
            "path": str(path),
            "report": payload,
            "note": "只用报告里的数字解释对照结果，不要编造未出现的指标。",
        }

    @staticmethod
    def parse_version_id(version_id: str):
        """解析工作台 version 令牌（``v3`` / ``3`` → 正整数，否则 ``None``）。"""
        from .helpers.version_id import WorkbenchVersionId

        return WorkbenchVersionId.parse(version_id)

    # --- workbench snapshot 读模型（磁盘 registry；UI hydrate 仍在 BFF）---

    @staticmethod
    def fetch_workbench_latest(strategy_key: str) -> Optional[Dict[str, Any]]:
        """最新仿真 version 行，或冷启动 version=0。"""
        from .services.workbench_snapshots import WorkbenchSnapshots

        return WorkbenchSnapshots.fetch_latest(strategy_key)

    @staticmethod
    def fetch_workbench_by_version(
        strategy_key: str,
        version: int,
    ) -> Optional[Dict[str, Any]]:
        """指定主 version 的磁盘 snapshot。"""
        from .services.workbench_snapshots import WorkbenchSnapshots

        return WorkbenchSnapshots.fetch_by_version(strategy_key, int(version))

    @staticmethod
    def list_workbench_versions(
        strategy_key: str,
        *,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """Version 下拉：新→旧，含 env_invalid / expires_soon。"""
        from .services.workbench_snapshots import WorkbenchSnapshots

        return WorkbenchSnapshots.list_dropdown(strategy_key, limit=limit)

    @staticmethod
    def parse_workbench_version_id(version_id: str) -> Optional[int]:
        """解析 ``v3`` / ``3``；非法返回 None。"""
        from .services.workbench_snapshots import WorkbenchSnapshots

        return WorkbenchSnapshots.parse_version_id(version_id)

    @staticmethod
    def workbench_ui_flags(
        strategy_key: str,
        row: Dict[str, Any],
    ) -> Dict[str, bool]:
        """工作台 UI 标志（是否有落盘 snapshot / 其它 version / env 失效）。"""
        from .services.workbench_snapshots import WorkbenchSnapshots

        return WorkbenchSnapshots.ui_flags(strategy_key, row)

    @staticmethod
    def parse_version_spec(raw: object) -> tuple:
        """``rsi_v1:3`` / ``demo/foo:v3`` → ``(策略, version int)``。"""
        from .helpers.version_id import WorkbenchVersionId

        text = str(raw or "").strip()
        if ":" not in text:
            raise ValueError("必须写成 策略:版本，例如 rsi_v1:3")
        name, _, vid = text.rpartition(":")
        name = name.strip()
        sid = WorkbenchVersionId.parse(vid)
        if not name or sid is None:
            raise ValueError("必须写成 策略:版本，例如 rsi_v1:3")
        return name, sid

    @staticmethod
    def resolve_default_enabled_key(
        explicit: Optional[str] = None,
    ) -> Dict[str, Any]:
        """解析启用策略 key；未指定时取第一个启用项。

        返回 ``{ok, key, message?, choices?}``；``ok=False`` 时信道自行退出。
        """
        needle = str(explicit or "").strip()
        if needle:
            info = Strategy.find(needle, enabled_only=True)
            if info is None:
                return {
                    "ok": False,
                    "key": "",
                    "message": f"策略不存在或未启用: {needle}",
                    "choices": Strategy.list_enabled_keys(),
                }
            return {"ok": True, "key": str(info.get("key") or needle)}

        enabled = Strategy.list_strategy_infos(enabled_only=True)
        if not enabled:
            return {
                "ok": False,
                "key": "",
                "message": (
                    "未指定 --strategy，且 userspace/strategies 下没有 "
                    "is_enabled=True 的合法策略。"
                    "请检查 settings.py 含 meta.key 与 is_enabled=True。"
                ),
                "choices": [],
            }
        chosen = enabled[0]
        key = str(chosen.get("key") or chosen.get("unique_relative_path") or "")
        message = ""
        if len(enabled) > 1:
            message = (
                "多个启用策略，默认使用 "
                f"key={chosen.get('key')}（{chosen.get('unique_relative_path')}）；"
                "可用 --strategy <meta.key> 指定"
            )
        return {"ok": True, "key": key, "message": message}

    @staticmethod
    def clear_all_simulation_results() -> Dict[str, Any]:
        """删除所有已发现策略的 ``results/simulations/``。"""
        from .services.artifacts import ArtifactRetention

        return ArtifactRetention.clear_all()

    @staticmethod
    def verify_settings_restore_fingerprint(
        strategy_key: str,
        version: int,
        settings_snapshot: Dict[str, Any],
    ) -> Optional[str]:
        """恢复前 round-trip：快照 execute_fp 须与 registry 一致；失败返回错误文案。"""
        from .engines.shared.services.strategy_settings import StrategySettings
        from .services.artifacts import ArtifactStore
        from .services.artifacts.version_meta import VersionMetaStore
        from .services.fingerprint import FingerprintCalculator

        folder = Strategy.resolve_folder(strategy_key)
        root = ArtifactStore.simulations_root(folder)
        entry = VersionMetaStore.get_registry_entry(root, str(int(version)))
        expected = str((entry or {}).get("execute_fp") or "").strip()
        if not expected:
            return None
        archive = VersionMetaStore.read_archive_context(root, str(int(version)))
        try:
            computed = FingerprintCalculator.to_execute_fingerprint(
                StrategySettings.from_dict(settings_snapshot),
                archive.get("entity_ids") or [],
            )
        except ValueError as exc:
            return f"配置快照无法计算指纹: {exc}"
        if computed != expected:
            return "配置快照与 version 指纹不一致"
        return None

    @staticmethod
    def probe_attribute_status(strategy_key: str, norm_step: str) -> Dict[str, Any]:
        """工作台归因按钮可见/可点探测。"""
        from .services.attribute_status import AttributeStatus

        return AttributeStatus.probe(strategy_key, norm_step)

    @staticmethod
    def load_attribution_report(
        *,
        strategy_key: str,
        normalized_step: str,
        group_id: str,
    ) -> Dict[str, Any]:
        """读取已落盘归因战役报告（BFF 勿 deep-import persist 文件名）。"""
        from .services.attribution_report import AttributionReport

        return AttributionReport.load(
            strategy_key=strategy_key,
            normalized_step=normalized_step,
            group_id=group_id,
        )

    # --- 报告产物读 IO（BFF hydrate / step_report / stock_detail）---

    @staticmethod
    def load_overall_report_ui(step: str, output_dir: Path) -> Optional[Dict[str, Any]]:
        """``overall_report.json`` → UI dict。"""
        from .services.report_io import StrategyReportIo

        return StrategyReportIo.load_overall_report_ui(step, Path(output_dir))

    @staticmethod
    def load_entity_list_ui(step: str, output_dir: Path) -> Optional[Dict[str, Any]]:
        """``entity_list`` → UI dict（未过滤）。"""
        from .services.report_io import StrategyReportIo

        return StrategyReportIo.load_entity_list_ui(step, Path(output_dir))

    @staticmethod
    def step_dir_has_entity(step: str, output_dir: Path, entity_id: str) -> bool:
        """仿真输出目录是否含该实体产物。"""
        from .services.report_io import StrategyReportIo

        return StrategyReportIo.step_dir_has_entity(step, Path(output_dir), entity_id)

    @staticmethod
    def enum_entity_has_data(output_dir: Path, entity_id: str) -> bool:
        from .services.report_io import StrategyReportIo

        return StrategyReportIo.enum_entity_has_data(Path(output_dir), entity_id)

    @staticmethod
    def price_entity_has_investments(output_dir: Path, entity_id: str) -> bool:
        from .services.report_io import StrategyReportIo

        return StrategyReportIo.price_entity_has_investments(Path(output_dir), entity_id)

    @staticmethod
    def load_price_investments(output_dir: Path, entity_id: str) -> List[Any]:
        from .services.report_io import StrategyReportIo

        return StrategyReportIo.load_price_investments(Path(output_dir), entity_id)

    @staticmethod
    def load_price_goals(output_dir: Path, entity_id: str) -> List[Any]:
        from .services.report_io import StrategyReportIo

        return StrategyReportIo.load_price_goals(Path(output_dir), entity_id)

    @staticmethod
    def load_enum_entity_results(output_dir: Path, entity_id: str) -> List[Any]:
        from .services.report_io import StrategyReportIo

        return StrategyReportIo.load_enum_entity_results(Path(output_dir), entity_id)

    @staticmethod
    def describe_enumerate_progress_hint() -> str:
        """CLI 枚举进度提示：探针区间占 PREP+PLAN 权重。"""
        from core.modules.backtest_engine.contracts import phase_probe_percent_range

        probe_from, probe_to = phase_probe_percent_range()
        return (
            f"进度: {probe_from}%→{probe_to}% 为调度探针，之后按 batch 推进；"
            "完成后输出结果摘要"
        )

    @staticmethod
    def load_sim_series_points(
        item: Mapping[str, Any],
        *,
        start_date: str = "",
        end_date: str = "",
        resolve_folder=None,
    ) -> Tuple[List[Tuple[str, float]], Dict[str, Any]]:
        """从 portfolio/price 回测产物读 (date, value) 点列（series_relation 勿 deep-import ArtifactStore）。"""
        from .services.sim_series import load_sim_series_points

        return load_sim_series_points(
            item,
            start_date=start_date,
            end_date=end_date,
            resolve_folder=resolve_folder,
        )


    @staticmethod
    def build_portfolio_event_timeline(
        version_dir,
        *,
        initial_capital: float = 0.0,
    ):
        """读资金层事件时间线 DTO（曲线 + 成交标记）；供 BFF 报告合并。"""
        from .engines.portfolio.report_manager.event_timeline import (
            build_portfolio_event_timeline,
        )

        return build_portfolio_event_timeline(
            version_dir, initial_capital=float(initial_capital or 0.0)
        )


__all__ = ["Strategy", "BackTestPipelines"]

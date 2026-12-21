"""Register JobPipeline kind handlers (BFF process)."""

from __future__ import annotations

import logging
from typing import Any, Dict

from core.bff.constants.job_resources import DATA_RENEW_ALL_RESOURCE
from core.infra.job_pipeline import JobPipeline

logger = logging.getLogger(__name__)


def register_job_pipeline_handlers() -> None:
    JobPipeline.register_handler("strategy_run", _handle_strategy_run)
    JobPipeline.register_handler("strategy_attribute", _handle_strategy_attribute)
    JobPipeline.register_handler("strategy_rolling", _handle_strategy_rolling)
    JobPipeline.register_handler("strategy_scan", _handle_strategy_scan)
    JobPipeline.register_handler("tag_run", _handle_tag_run)
    JobPipeline.register_handler("data_renew", _handle_data_renew)
    JobPipeline.register_handler("import_data", _handle_import_data)
    # import_data 进度在 Setup 侧；注入读函数，避免 job_pipeline → setup
    try:
        from core.infra.setup import Setup

        JobPipeline.set_import_progress_reader(Setup.runtime.read_import_progress)
        # BFF 冷启动：管道里已无 import_data，但 progress/import.json 可能仍卡在 running。
        running = JobPipeline.get_running_job()
        live = bool(running and str(running.get("kind") or "") == "import_data")
        Setup.runtime.reconcile_orphan_import_progress(live=live)
    except Exception:
        logger.debug("import progress reader not wired", exc_info=True)


def _handle_strategy_run(job: Dict[str, Any]) -> Dict[str, Any]:
    from core.bff.APIs.strategy.routes.runner.workbench_run import WorkbenchRunLauncher

    payload = job.get("payload") if isinstance(job.get("payload"), dict) else {}
    name = str(job.get("resource_key") or "").strip()
    step = str(payload.get("step") or "").strip()
    settings = payload.get("api_settings")
    if not isinstance(settings, dict):
        settings = {}
    return WorkbenchRunLauncher.start_now(
        strategy_name=name,
        step=step,
        api_settings=settings,
        force_refresh=bool(payload.get("force_refresh")),
        expected_rev=payload.get("expected_rev"),
        force_settings_write=bool(payload.get("force_settings_write")),
    )


def _handle_strategy_attribute(job: Dict[str, Any]) -> Dict[str, Any]:
    from core.bff.APIs.strategy.routes.attribution.attribute_run import (
        AttributeRunLauncher,
    )

    payload = job.get("payload") if isinstance(job.get("payload"), dict) else {}
    name = str(job.get("resource_key") or "").strip()
    step = str(payload.get("step") or "").strip()
    return AttributeRunLauncher.start_now(
        strategy_name=name,
        step=step,
        force_refresh=bool(payload.get("force_refresh")),
    )


def _handle_strategy_rolling(job: Dict[str, Any]) -> Dict[str, Any]:
    from core.bff.APIs.strategy.routes.rolling.rolling_run import RollingRunLauncher

    payload = job.get("payload") if isinstance(job.get("payload"), dict) else {}
    name = str(job.get("resource_key") or "").strip()
    return RollingRunLauncher.start_now(
        strategy_name=name,
        force_refresh=bool(payload.get("force_refresh")),
    )


def _handle_strategy_scan(job: Dict[str, Any]) -> Dict[str, Any]:
    from core.bff.APIs.strategy.routes.runner.scanner_run import ScannerRunLauncher

    payload = job.get("payload") if isinstance(job.get("payload"), dict) else {}
    name = str(job.get("resource_key") or "").strip()
    run_pp = payload.get("run_post_process")
    if run_pp is None:
        run_pp = True
    return ScannerRunLauncher.start_now(
        strategy_name=name,
        demo=bool(payload.get("demo")),
        force=bool(payload.get("force")),
        run_post_process=bool(run_pp),
    )


def _handle_tag_run(job: Dict[str, Any]) -> Dict[str, Any]:
    from core.bff.APIs.tag.routes.runner.tag_run import TagRunLauncher

    name = str(job.get("resource_key") or "").strip()
    return TagRunLauncher.start_now(tag_key=name)


def _handle_data_renew(job: Dict[str, Any]) -> Dict[str, Any]:
    from core.bff.APIs.data.sources.renew_launcher import DataRenewLauncher

    resource = str(job.get("resource_key") or "").strip()
    payload = job.get("payload") if isinstance(job.get("payload"), dict) else {}
    source = str(payload.get("source") or "").strip()
    if not source and resource not in ("", DATA_RENEW_ALL_RESOURCE):
        source = resource
    return DataRenewLauncher.start_now(
        source or None,
        force=bool(payload.get("force")),
    )


def _handle_import_data(job: Dict[str, Any]) -> Dict[str, Any]:
    from core.bff.APIs.platform.setup.import_data_launcher import ImportDataLauncher

    payload = job.get("payload") if isinstance(job.get("payload"), dict) else {}
    pack_kind = str(payload.get("pack_kind") or "demo").strip().lower() or "demo"
    return ImportDataLauncher.start_now(
        pack_kind=pack_kind,
        force=bool(payload.get("force")),
    )

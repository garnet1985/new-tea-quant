"""BFF scanner async shell: JobPipeline submit / lease / thread; domain on ``Strategy.scan_*``."""

from __future__ import annotations

import logging
import threading
import uuid
from typing import Any, Dict, Optional

from core.infra.job_pipeline import JobPipeline
from core.infra.job_pipeline.contracts import JobRunningBusyError
from core.modules.strategy import Strategy

logger = logging.getLogger(__name__)


class ScannerRunLauncher:
    """UI 异步扫描：校验后入队；handler 占 running 槽并在后台跑 ``Strategy.scan_run``。"""

    _LOCK = threading.Lock()
    _ACTIVE_JOB_ID: Optional[str] = None

    @classmethod
    def trigger(
        cls,
        *,
        strategy_name: str,
        demo: bool = False,
        force: bool = False,
        run_post_process: bool = True,
    ) -> Dict[str, Any]:
        """校验后交给 ``JobPipeline.submit``。"""
        name = str(strategy_name or "").strip()
        if not name:
            return {"is_triggered": False, "reason": "strategy_name 无效"}

        block = Strategy.scan_block_reason(demo=bool(demo))
        if block:
            return {"is_triggered": False, "reason": block}

        return JobPipeline.submit(
            {
                "kind": "strategy_scan",
                "resource_key": name,
                "label": f"strategy_scan:{name}",
                "domains": ["data", "strategy"],
                "payload": {
                    "demo": bool(demo),
                    "force": bool(force),
                    "run_post_process": bool(run_post_process),
                },
            }
        )

    @classmethod
    def start_now(
        cls,
        *,
        strategy_name: str,
        demo: bool = False,
        force: bool = False,
        run_post_process: bool = True,
    ) -> Dict[str, Any]:
        """管道 handler 调用：立刻开跑，不再入队。"""
        name = str(strategy_name or "").strip()
        if not name:
            return {"is_triggered": False, "reason": "strategy_name 无效"}

        block = Strategy.scan_block_reason(demo=bool(demo))
        if block:
            return {"is_triggered": False, "reason": block}

        with cls._LOCK:
            if cls._has_active_scan_locked():
                return {
                    "is_triggered": False,
                    "reason": "已有扫描任务在运行中，请稍后重试",
                }
            jid = f"scan-{uuid.uuid4().hex[:12]}"
            cls._ACTIVE_JOB_ID = jid

        Strategy.seed_scan_progress(
            name,
            jid,
            demo=bool(demo),
            force=bool(force),
            run_post_process=bool(run_post_process),
        )
        thread = threading.Thread(
            target=cls._background_scan_job,
            args=(jid, name),
            kwargs={
                "demo": bool(demo),
                "force": bool(force),
                "run_post_process": bool(run_post_process),
            },
            daemon=True,
            name=f"scanner-run-{jid[:8]}",
        )
        thread.start()
        return {"is_triggered": True, "job_id": jid, "strategy_name": name}

    @classmethod
    def get_progress(cls, *, strategy_name: str, job_id: str) -> Optional[Dict[str, Any]]:
        return Strategy.get_scan_progress(strategy_name, job_id)

    @classmethod
    def _has_active_scan_locked(cls) -> bool:
        return bool(str(cls._ACTIVE_JOB_ID or "").strip())

    @classmethod
    def _clear_active(cls, job_id: str) -> None:
        with cls._LOCK:
            if str(cls._ACTIVE_JOB_ID or "").strip() == str(job_id).strip():
                cls._ACTIVE_JOB_ID = None

    @staticmethod
    def _notify_finished() -> None:
        try:
            JobPipeline.notify_job_finished()
        except Exception:
            logger.exception("JobPipeline.notify_job_finished after scan failed")

    @classmethod
    def _background_scan_job(
        cls,
        job_id: str,
        strategy_name: str,
        *,
        demo: bool,
        force: bool,
        run_post_process: bool,
    ) -> None:
        lease = JobPipeline.running_lease(
            kind="strategy_scan",
            job_id=job_id,
            resource_key=strategy_name,
            label=f"strategy_scan:{strategy_name}",
            domains=["data", "strategy"],
        )
        acquired = False
        try:
            lease.acquire()
            acquired = True
        except JobRunningBusyError as exc:
            Strategy.fail_scan_progress(strategy_name, job_id, str(exc))
            cls._clear_active(job_id)
            cls._notify_finished()
            return

        try:
            if JobPipeline.is_cancel_requested(job_id):
                Strategy.fail_scan_progress(strategy_name, job_id, "用户取消")
                return
            Strategy.scan_run(
                strategy_name,
                progress_id=job_id,
                demo=bool(demo),
                force=bool(force),
                run_post_process=bool(run_post_process),
            )
        except Exception:
            logger.exception(
                "background scan job failed job_id=%s strategy=%s",
                job_id,
                strategy_name,
            )
        finally:
            if acquired:
                try:
                    lease.release()
                except Exception:
                    logger.exception("scan lease release failed job_id=%s", job_id)
            cls._clear_active(job_id)
            cls._notify_finished()


def get_scan_page_context() -> Dict[str, Any]:
    return Strategy.scan_page_context()


def get_scan_readiness(*, strategy_name: str, demo: bool = False) -> Dict[str, Any]:
    return Strategy.scan_readiness(strategy_name, demo=bool(demo))


def get_scan_progress(*, strategy_name: str, job_id: str) -> Optional[Dict[str, Any]]:
    return ScannerRunLauncher.get_progress(
        strategy_name=strategy_name, job_id=job_id
    )


def trigger_strategy_scan_run(
    *,
    strategy_name: str,
    demo: bool = False,
    force: bool = False,
    run_post_process: bool = True,
) -> Dict[str, Any]:
    return ScannerRunLauncher.trigger(
        strategy_name=strategy_name,
        demo=bool(demo),
        force=bool(force),
        run_post_process=bool(run_post_process),
    )


__all__ = [
    "ScannerRunLauncher",
    "get_scan_page_context",
    "get_scan_progress",
    "get_scan_readiness",
    "trigger_strategy_scan_run",
]

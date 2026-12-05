"""ScannerJobExecutor：按 BE batch 上报 on_progress（JobPipeline 心跳）。"""

from __future__ import annotations

import pytest

from core.modules.backtest_engine.contracts import JobReport, RunProgress
from core.modules.strategy.core.engines.scanner.executor import ScannerJobExecutor

pytestmark = pytest.mark.force_run


def test_receive_task_result_emits_batch_progress_payload():
    snapshots = []

    def on_progress(snap):
        snapshots.append(dict(snap))

    ScannerJobExecutor.bind_progress(on_progress)
    try:
        ScannerJobExecutor.on_receive_task_result(
            JobReport(job_id="b1", success=True, data={}),
            RunProgress(finished=1, total=40, ok=1, fail=0),
        )
        ScannerJobExecutor.on_receive_task_result(
            JobReport(job_id="b2", success=False, data={}),
            RunProgress(finished=3, total=40, ok=2, fail=1),
        )
    finally:
        ScannerJobExecutor.clear_progress()

    assert len(snapshots) == 2
    assert snapshots[0]["total_jobs"] == 40
    assert snapshots[0]["completed_jobs"] == 1
    assert snapshots[0]["failed_jobs"] == 0
    assert snapshots[1]["total_jobs"] == 40
    assert snapshots[1]["completed_jobs"] == 2
    assert snapshots[1]["failed_jobs"] == 1


def test_emit_progress_noop_without_bind():
    ScannerJobExecutor.clear_progress()
    # 不应抛
    ScannerJobExecutor.on_receive_task_result(
        JobReport(job_id="b1", success=True, data={}),
        RunProgress(finished=1, total=10, ok=1, fail=0),
    )

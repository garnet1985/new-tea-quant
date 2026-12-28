"""Tests for userspace temp cleanup."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from core.infra.job_pipeline import JobPipeline
from core.infra.project_context import ProjectContext
from core.modules.cli.dev.scripts.temp_cleanup import TempCleanup

pytestmark = pytest.mark.force_run


@pytest.fixture
def userspace_layout(tmp_path, monkeypatch):
    strategies = tmp_path / "strategies" / "demo" / "nested" / "my_strategy"
    sim = strategies / "results" / "simulations" / "enum" / "v1"
    scan = strategies / "results" / "scan" / "20251231"
    ntq = tmp_path / "system" / ".ntq" / "runtime"
    sim.mkdir(parents=True)
    scan.mkdir(parents=True)
    ntq.mkdir(parents=True)
    (sim / "out.json").write_text("{}", encoding="utf-8")
    (scan / "opportunities.csv").write_text("x", encoding="utf-8")
    (ntq / "job_pipeline_running.json").write_text("{}", encoding="utf-8")
    (strategies / "settings.py").write_text("settings = {}\n", encoding="utf-8")
    (strategies / "strategy.py").write_text(
        "\n".join(
            [
                "from core.modules.strategy.hooks import StrategyHooks",
                "class StrategyHooksImpl(StrategyHooks):",
                "    def is_opportunity(self, ctx, records):",
                "        return False",
                "",
            ]
        ),
        encoding="utf-8",
    )

    monkeypatch.setenv("NTQ_USERSPACE_ROOT", str(tmp_path))
    ProjectContext.cache.clear_userspace_cache()
    return tmp_path


def test_run_temp_cleanup_rejects_when_task_busy(userspace_layout):
    with patch.object(
        JobPipeline,
        "get_running_job",
        return_value={"label": "Tag 计算中", "kind": "tag_run", "job_id": "x"},
    ):
        out = TempCleanup.run(clear_userspace_ntq=True)
    assert out["ok"] is False
    assert out["error"] == "task_busy"
    assert (userspace_layout / "system" / ".ntq").exists()


def test_run_temp_cleanup_selected_targets(userspace_layout):
    with patch.object(
        JobPipeline,
        "get_running_job",
        return_value=None,
    ), patch.object(
        TempCleanup,
        "_discovered_strategy_folders",
        return_value=[Path("demo/nested/my_strategy")],
    ):
        out = TempCleanup.run(
            clear_backtest_results=True,
            clear_scan_results=True,
            clear_userspace_ntq=True,
        )
    assert out == {"ok": True, "message": "缓存已经全部清理"}
    assert not (
        userspace_layout
        / "strategies"
        / "demo"
        / "nested"
        / "my_strategy"
        / "results"
        / "simulations"
    ).exists()
    assert not (
        userspace_layout
        / "strategies"
        / "demo"
        / "nested"
        / "my_strategy"
        / "results"
        / "scan"
    ).exists()
    assert not (userspace_layout / "system" / ".ntq").exists()


def test_run_temp_cleanup_nothing_selected():
    out = TempCleanup.run()
    assert out["ok"] is False
    assert out["error"] == "nothing_selected"


def test_run_temp_cleanup_static_packages_only(userspace_layout):
    packages = userspace_layout / "system" / ".ntq" / "packages" / "demo"
    packages.mkdir(parents=True)
    (packages / "data_demo.zip").write_bytes(b"PK\x03\x04")
    with patch.object(JobPipeline, "get_running_job", return_value=None):
        out = TempCleanup.run(clear_static_packages=True)
    assert out["ok"] is True
    assert not packages.exists()
    assert (userspace_layout / "system" / ".ntq").exists()

"""start_strategy_job / read_report 合并入口。"""

from __future__ import annotations

from unittest.mock import patch

from core.modules.agent.core.code.tools.strategy.jobs import (
    STRATEGY_JOBS,
    start_strategy_job,
)
from core.modules.agent.core.code.tools.strategy.reports import (
    REPORT_KINDS,
    read_report,
)
from core.modules.agent.core.code.tools.tool_catalog import ToolCatalog
from core.modules.agent.core.code.tools.tool_runner import _HANDLERS


def test_catalog_and_runner_register_unified():
    cat = ToolCatalog()
    assert cat.get("start_strategy_job") is not None
    assert cat.get("read_report") is not None
    assert "start_strategy_job" in _HANDLERS
    assert "read_report" in _HANDLERS


def test_start_strategy_job_missing_job():
    out = start_strategy_job({"key": "demo"})
    assert out["ok"] is False
    assert "job" in out["error"]


def test_start_strategy_job_unknown_job():
    out = start_strategy_job({"key": "demo", "job": "nope"})
    assert out["ok"] is False
    assert "未知 job" in out["error"]


def test_start_strategy_job_dispatches_alias():
    with patch(
        "core.modules.agent.core.code.tools.strategy.jobs.bg.start_enumerate",
        return_value={"ok": True, "task_id": "enum-1"},
    ) as mock_enum:
        out = start_strategy_job(
            {"key": "demo", "job": "enum", "ignore_cache": True}
        )
    assert out["ok"] is True
    assert out["job"] == "enumerate"
    mock_enum.assert_called_once_with(
        {"key": "demo", "ignore_cache": True}
    )


def test_start_strategy_job_scan_strips_ignore_cache():
    with patch(
        "core.modules.agent.core.code.tools.strategy.jobs.bg.start_scan",
        return_value={"ok": True, "task_id": "scan-1"},
    ) as mock_scan:
        out = start_strategy_job(
            {"key": "demo", "job": "scan", "ignore_cache": True}
        )
    assert out["ok"] is True
    assert out["job"] == "scan"
    mock_scan.assert_called_once_with({"key": "demo"})


def test_start_strategy_job_covers_all_handlers():
    assert STRATEGY_JOBS == frozenset(
        {
            "enumerate",
            "price_factor",
            "portfolio",
            "simulate",
            "attribute_enumerate",
            "attribute_price",
            "attribute_portfolio",
            "rolling",
            "scan",
        }
    )


def test_read_report_missing_kind():
    out = read_report({"key": "demo"})
    assert out["ok"] is False
    assert "kind" in out["error"]


def test_read_report_unknown_kind():
    out = read_report({"key": "demo", "kind": "nope"})
    assert out["ok"] is False
    assert "未知 kind" in out["error"]


def test_read_report_rejects_bad_passthrough():
    out = read_report(
        {"kind": "rolling", "key": "demo", "stock_id": "600519.SH"}
    )
    assert out["ok"] is False
    assert "不支持的参数" in out["error"]


def test_read_report_dispatches_execution_alias():
    with patch(
        "core.modules.agent.core.code.tools.strategy.reports.rr.read_execution_report",
        return_value={"ok": True, "key": "demo", "layer": "price"},
    ) as mock_exec:
        out = read_report(
            {"kind": "backtest", "key": "demo", "layer": "price"}
        )
    assert out["ok"] is True
    assert out["kind"] == "execution"
    mock_exec.assert_called_once_with({"key": "demo", "layer": "price"})


def test_read_report_kinds():
    assert REPORT_KINDS == frozenset(
        {
            "execution",
            "attribution",
            "rolling",
            "scan",
            "tag",
            "entity",
            "sim_series",
        }
    )

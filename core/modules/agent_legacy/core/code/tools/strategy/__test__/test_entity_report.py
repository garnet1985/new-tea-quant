"""read_strategy_entity_report 参数闸与摘要裁剪。"""

from __future__ import annotations

from core.modules.agent_legacy.core.code.tools.strategy.entity_report import (
    _brief_investment,
    read_strategy_entity_report,
)
from core.modules.agent_legacy.core.code.executor.worker.work_lanes import resolve_allowlist


def test_entity_report_rejects_bad_args() -> None:
    assert read_strategy_entity_report({}).get("ok") is False
    assert read_strategy_entity_report({"key": "x"}).get("ok") is False
    assert (
        read_strategy_entity_report(
            {"key": "x", "stock_id": "600519.SH", "layer": "nope"}
        ).get("ok")
        is False
    )


def test_brief_investment_picks_roi() -> None:
    row = {
        "trigger_date": "20240102",
        "lifecycle": "completed",
        "entry": {"date": "20240103", "price": 10.5},
        "exit_info": {"date": "20240110", "price": 11.0},
        "outcome": {"weighted_roi": 0.0476},
        "holding": {"holding_days": 5},
    }
    brief = _brief_investment(row)
    assert brief["entry_date"] == "20240103"
    assert brief["weighted_roi"] == 0.0476
    assert brief["holding_days"] == 5


def test_entity_tool_on_strategy_common() -> None:
    # 报告类仍在 strategy 公共只读；构思期也可读实体（收尾/追问）
    allow = resolve_allowlist("strategy", "ideate")
    assert "read_strategy_entity_report" in allow
    assert "list_indicators" in allow
    # 搜网不进 run 公共
    run_allow = resolve_allowlist("strategy", "run.price_factor")
    assert "read_strategy_entity_report" in run_allow
    assert "web_search" not in run_allow
    assert "list_indicators" not in run_allow

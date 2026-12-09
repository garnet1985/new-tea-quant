"""五场景 + handoff / scan 契约冒烟（不跑真回测）。"""

from __future__ import annotations

from typing import Any

import pytest

from core.modules.agent_legacy.core.code.executor.worker.work_lanes import (
    resolve_allowlist,
    resolve_work_tool_gate,
)
from core.modules.agent_legacy.core.code.tools.general.work_handoff import handoff_work
from core.modules.agent_legacy.core.code.tools.data import inspect_data


def test_scene_data_gap_strategy_probes_not_write_ext() -> None:
    """抽象概念表达不了：策略侧可探查，不可硬写 tag/data_ext。"""
    allow = resolve_allowlist("strategy", "author")
    assert "list_data_contract_keys" in allow
    assert "describe_data_contract" in allow
    assert "list_tag_summaries" in allow
    assert "list_indicators" in allow
    assert "handoff_work" in allow
    assert "create_tag" not in allow
    assert "create_table" not in allow
    assert "create_data_contract" not in allow


def test_scene_own_data_handoff_data_ext() -> None:
    """自有数据/CSV：handoff → data_ext.table，无一键灌库工具。"""
    lane, kind, allow, _ = resolve_work_tool_gate("在 ntq_demo 建一张表放 CSV")
    assert lane == "data_ext"
    assert kind == "table"
    assert allow is not None
    assert "create_table" in allow
    assert "start_data_renew" not in allow  # 灌库不是 renew 捷径
    bad = handoff_work({"to_lane": "config_ops", "reason": "改配置"})
    assert bad.get("ok") is False


def test_scene_partial_universe_author_has_probe() -> None:
    """部分股票回测：author 闸开着，采样约定在 prompt（契约侧可写 settings）。"""
    allow = resolve_allowlist("strategy", "author")
    assert "write_strategy_files" in allow
    assert "list_stock_pool_dimensions" in allow


def test_scene_scan_blocked_ops_scan_chain() -> None:
    """扫不了：ops.scan 含就绪检查 + renew + start_scan。"""
    lane, kind, allow, _ = resolve_work_tool_gate("扫描今日机会")
    assert lane == "strategy"
    assert kind == "ops.scan"
    assert allow is not None
    for name in (
        "check_scan_readiness",
        "check_data_freshness",
        "start_data_renew",
        "read_renew_progress",
        "start_scan",
        "handoff_work",
    ):
        assert name in allow


def test_scene_renew_before_scan_or_handoff_data_ops() -> None:
    """为扫先更新：可留在 ops.scan，或 handoff data_ops.renew。"""
    scan = resolve_allowlist("strategy", "ops.scan")
    assert "start_data_renew" in scan
    lane, kind, allow, _ = resolve_work_tool_gate("renew 一下数据")
    assert lane == "data_ops"
    assert kind == "renew"
    assert allow is not None
    assert "start_data_renew" in allow


def test_handoff_rejects_config_and_requires_dext_kind() -> None:
    assert handoff_work({"to_lane": "config_ops", "reason": "x"}).get("ok") is False
    assert handoff_work({"to_lane": "strategy", "reason": "x"}).get("ok") is False
    missing = handoff_work({"to_lane": "data_ext", "reason": "缺表"})
    assert missing.get("ok") is False
    assert "to_kind" in str(missing.get("error") or "")


def test_freshness_payload_has_needing_list(monkeypatch: pytest.MonkeyPatch) -> None:
    class _Mgr:
        def sources_needing_renew(self) -> list[str]:
            return ["demo_src"]

        @staticmethod
        def get_data_end_meta_light() -> dict[str, Any]:
            return {"end": "2024-01-01"}

    monkeypatch.setattr(inspect_data, "DataSourceManager", _Mgr)
    out = inspect_data.check_data_freshness({})
    assert out.get("ok") is True
    assert out.get("sources_needing_renew") == ["demo_src"]
    assert out.get("needing_count") == 1

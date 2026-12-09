"""strategy lane：推断与白名单。"""

from __future__ import annotations

from core.modules.agent_legacy.core.code.executor.worker.strategy_lane import (
    infer_strategy_kind,
    infer_work_lane,
    resolve_strategy_allowlist,
    resolve_work_tool_gate,
)


def test_infer_lane_strategy() -> None:
    assert infer_work_lane("帮我跑一下策略的机会盘点") == "strategy"
    assert infer_work_lane("给 demo 打个标签") == "tag"
    assert infer_work_lane("renew 一下行情") == "data_ops"


def test_infer_strategy_kinds() -> None:
    assert infer_strategy_kind("新建一个策略写 strategy.py") == "author"
    assert infer_strategy_kind("对 macd 做机会盘点") == "run.enumerate"
    assert infer_strategy_kind("看信号有没有用做价格回测") == "run.price_factor"
    assert infer_strategy_kind("跑资金回测") == "run.portfolio"
    assert infer_strategy_kind("三层串联回测 simulate") == "run.simulate"
    assert infer_strategy_kind("做一下归因") == "analyze.attribute"
    assert infer_strategy_kind("滚动对照") == "analyze.rolling"
    assert infer_strategy_kind("扫描今日机会") == "ops.scan"
    assert infer_strategy_kind("validate 失败帮我排查") == "investigate"
    assert infer_strategy_kind("帮我设计一个策略点子") == "ideate"


def test_ideate_allowlist_no_writes() -> None:
    allow = resolve_strategy_allowlist("ideate")
    assert "read_file" in allow
    assert "list_strategy_summaries" in allow
    assert "list_indicators" in allow
    assert "list_stock_pool_dimensions" in allow
    assert "list_data_contract_keys" in allow
    assert "list_tag_summaries" in allow
    assert "check_scan_readiness" in allow
    assert "create_strategy" not in allow
    assert "write_strategy_files" not in allow
    assert "start_enumerate" not in allow


def test_author_allowlist() -> None:
    allow = resolve_strategy_allowlist("author")
    assert "create_strategy" in allow
    assert "validate_strategy" in allow
    assert "set_strategy_enabled" in allow
    assert "list_indicators" in allow
    assert "describe_data_contract" in allow
    assert "start_tag" not in allow
    assert "create_table" not in allow


def test_ops_scan_allows_renew_chain() -> None:
    allow = resolve_strategy_allowlist("ops.scan")
    assert "check_scan_readiness" in allow
    assert "start_data_renew" in allow
    assert "read_renew_progress" in allow
    assert "start_scan" in allow
    assert "create_strategy" not in allow
    assert "handoff_work" in allow
    assert "complete_work_handoff" in allow


def test_gate_continues_reuses_kind() -> None:
    lane, kind, allow, force = resolve_work_tool_gate(
        "那接着呢",
        continues=True,
        existing_task_kind="strategy.author",
    )
    assert lane == "strategy"
    assert kind == "author"
    assert force is False
    assert allow is not None
    assert "create_strategy" in allow


def test_gate_non_strategy_no_filter() -> None:
    lane, kind, allow, force = resolve_work_tool_gate("随便聊两句天气")
    assert lane == ""
    assert kind == ""
    assert allow is None
    assert force is False

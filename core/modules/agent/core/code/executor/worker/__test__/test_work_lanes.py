"""work lanes：全车道推断与白名单。"""

from __future__ import annotations

from core.modules.agent.core.code.executor.worker.work_lanes import (
    PENDING_PLAN,
    PENDING_PORTFOLIO,
    PENDING_TAG_PLAN,
    infer_work_lane,
    is_plan_confirm_utterance,
    resolve_allowlist,
    resolve_work_tool_gate,
    upgrade_kind_after_confirm,
)


def test_infer_lanes() -> None:
    assert infer_work_lane("帮我跑策略机会盘点") == "strategy"
    assert infer_work_lane("新建一个标签") == "tag"
    assert infer_work_lane("renew 行情") == "data_ops"
    assert infer_work_lane("在 ntq_demo 里建一张表") == "data_ext"
    assert infer_work_lane("改一下 data.json") == "config_ops"


def test_tag_gate() -> None:
    lane, kind, allow, force = resolve_work_tool_gate("新建标签写 tag.py")
    assert lane == "tag"
    assert kind == "author"
    assert force is False
    assert allow is not None
    assert "create_tag" in allow
    assert "set_tag_enabled" in allow
    assert "list_indicators" in allow
    assert "describe_data_contract" in allow
    assert "create_strategy" not in allow


def test_data_ops_renew() -> None:
    lane, kind, allow, force = resolve_work_tool_gate("renew 一下数据")
    assert lane == "data_ops"
    assert kind == "renew"
    assert force is False
    assert allow is not None
    assert "start_data_renew" in allow
    assert "create_table" not in allow


def test_data_ext_table() -> None:
    lane, kind, allow, force = resolve_work_tool_gate("帮我建表 cust_demo_x")
    assert lane == "data_ext"
    assert kind == "table"
    assert force is False
    assert allow is not None
    assert "create_table" in allow
    assert "start_enumerate" not in allow


def test_config_ops_readonly() -> None:
    lane, kind, allow, force = resolve_work_tool_gate("data.json 里 default 怎么配")
    assert lane == "config_ops"
    assert kind == "inspect"
    assert force is False
    assert allow is not None
    assert "lookup_settings_field" in allow
    assert "lookup_product_version" in allow
    assert "start_data_renew" not in allow
    assert "create_table" not in allow


def test_data_ext_empty_kind_readonly_common() -> None:
    allow = resolve_allowlist("data_ext", "")
    assert "list_data_tables" in allow
    assert "create_table" not in allow
    assert "create_data_contract" not in allow


def test_data_ops_inspect_has_describe_contract() -> None:
    allow = resolve_allowlist("data_ops", "inspect")
    assert "describe_data_contract" in allow
    assert "list_data_contract_keys" in allow


def test_continues_tag() -> None:
    lane, kind, allow, force = resolve_work_tool_gate(
        "继续",
        continues=True,
        existing_task_kind="tag.run",
    )
    assert lane == "tag"
    assert kind == "run"
    assert force is False
    assert allow is not None
    assert "start_tag" in allow


def test_strategy_ideate_still() -> None:
    allow = resolve_allowlist("strategy", "ideate")
    assert "create_strategy" not in allow
    assert "list_strategy_summaries" in allow
    assert "list_indicators" in allow


def test_decision_not_a_kind() -> None:
    from core.modules.agent.core.code.executor.worker.work_lanes import (
        STRATEGY_KINDS,
        infer_strategy_kind,
    )

    assert "run.decision" not in STRATEGY_KINDS
    # 决策模拟不进 agent：不落到专用 kind，避免空白名单死胡同
    assert infer_strategy_kind("帮我做决策模拟") != "run.decision"


def test_confirm_utterance() -> None:
    assert is_plan_confirm_utterance("执行")
    assert is_plan_confirm_utterance("可以")
    assert is_plan_confirm_utterance("按这个来")
    assert not is_plan_confirm_utterance("执行一下看看能不能改参数")


def test_upgrade_after_confirm() -> None:
    assert upgrade_kind_after_confirm("strategy", "ideate", PENDING_PLAN) == "author"
    assert (
        upgrade_kind_after_confirm("strategy", "ideate", PENDING_PORTFOLIO)
        == "run.portfolio"
    )
    assert upgrade_kind_after_confirm("tag", "ideate", PENDING_TAG_PLAN) == "author"
    assert upgrade_kind_after_confirm("strategy", "author", PENDING_PLAN) == "author"


def test_gate_confirm_opens_author() -> None:
    lane, kind, allow, force = resolve_work_tool_gate(
        "执行",
        continues=False,
        existing_task_kind="strategy.ideate",
        pending=PENDING_PLAN,
    )
    assert lane == "strategy"
    assert kind == "author"
    assert force is True
    assert allow is not None
    assert "create_strategy" in allow
    assert "write_strategy_files" in allow


def test_gate_confirm_tag() -> None:
    lane, kind, allow, force = resolve_work_tool_gate(
        "按这个来",
        existing_task_kind="tag.ideate",
        pending=PENDING_TAG_PLAN,
    )
    assert lane == "tag"
    assert kind == "author"
    assert force is True
    assert allow is not None
    assert "create_tag" in allow


def test_gate_confirm_portfolio() -> None:
    lane, kind, allow, force = resolve_work_tool_gate(
        "开跑",
        existing_task_kind="strategy.ideate",
        pending=PENDING_PORTFOLIO,
    )
    assert lane == "strategy"
    assert kind == "run.portfolio"
    assert force is True
    assert allow is not None
    assert "start_portfolio" in allow


def test_gate_pending_ideate_continues_stays_readonly() -> None:
    lane, kind, allow, force = resolve_work_tool_gate(
        "那名称改成 macd_v2 怎么样",
        continues=True,
        existing_task_kind="strategy.ideate",
        pending=PENDING_PLAN,
    )
    assert lane == "strategy"
    assert kind == "ideate"
    assert force is True
    assert allow is not None
    assert "create_strategy" not in allow
    assert "list_strategy_summaries" in allow

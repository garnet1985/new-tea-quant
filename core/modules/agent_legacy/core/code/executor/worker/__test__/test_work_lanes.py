"""work lanes：全车道推断与白名单。"""

from __future__ import annotations

from core.modules.agent_legacy.core.code.executor.worker.work_lanes import (
    PENDING_PLAN,
    PENDING_PORTFOLIO,
    PENDING_TAG_PLAN,
    infer_work_lane,
    is_go_now,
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
    from core.modules.agent_legacy.core.code.executor.worker.work_lanes import (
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
    assert is_plan_confirm_utterance("确认，开始")
    assert is_plan_confirm_utterance("没问题，测试吧")
    assert not is_plan_confirm_utterance("执行一下看看能不能改参数")
    assert is_plan_confirm_utterance(
        "对我们现有的数据使用这个方案测试，不是只是针对深科技哈",
        loose=True,
    )
    assert not is_plan_confirm_utterance(
        "对我们现有的数据使用这个方案测试，不是只是针对深科技哈",
    )
    assert is_plan_confirm_utterance(
        "对，就是这套准则，请在历史数据里测试一下，看看结果如何",
        loose=True,
    )
    # 修错重跑：须 go_now，不能落到空 lane 空转
    fix_rerun = "应该是刚才的代码有错误，检查一下重新跑一次"
    assert is_plan_confirm_utterance(fix_rerun, loose=True)
    lane_f, kind_f, allow_f, force_f = resolve_work_tool_gate(
        fix_rerun,
        existing_task_kind="",
        pending="",
    )
    assert force_f is True and lane_f == "strategy" and kind_f == "investigate"
    assert allow_f is not None and "write_strategy_files" in allow_f
    assert "start_price_factor" in allow_f
    lane, kind, allow, force = resolve_work_tool_gate(
        "对，就是这套准则，请在历史数据里测试一下，看看结果如何",
        existing_task_kind="strategy.ideate",
        pending="",
    )
    assert force is True and kind == "investigate"
    assert allow is not None and "start_price_factor" in allow
    # Task 丢了也要开 strategy 闸，不能落到无 lane
    lane3, kind3, allow3, force3 = resolve_work_tool_gate(
        "对，就是这套准则，请在历史数据里测试一下，看看结果如何",
        existing_task_kind="",
        pending="",
    )
    assert force3 is True and lane3 == "strategy" and kind3 == "investigate"
    assert allow3 is not None and "write_strategy_files" in allow3


def test_upgrade_after_confirm() -> None:
    assert upgrade_kind_after_confirm("strategy", "ideate", PENDING_PLAN) == "investigate"
    assert (
        upgrade_kind_after_confirm("strategy", "ideate", PENDING_PORTFOLIO)
        == "run.portfolio"
    )
    assert upgrade_kind_after_confirm("tag", "ideate", PENDING_TAG_PLAN) == "author"
    assert upgrade_kind_after_confirm("strategy", "author", PENDING_PLAN) == "investigate"
    assert upgrade_kind_after_confirm("tag", "ideate", PENDING_PLAN) == "run"


def test_gate_confirm_opens_author() -> None:
    lane, kind, allow, force = resolve_work_tool_gate(
        "执行",
        continues=False,
        existing_task_kind="strategy.ideate",
        pending=PENDING_PLAN,
    )
    assert lane == "strategy"
    assert kind == "investigate"
    assert force is True
    assert allow is not None
    assert "create_strategy" in allow
    assert "write_strategy_files" in allow
    assert "start_price_factor" in allow

    lane2, kind2, allow2, force2 = resolve_work_tool_gate(
        "好的，开始",
        existing_task_kind="strategy.ideate",
        pending=PENDING_PLAN,
    )
    assert kind2 == "investigate" and force2 is True
    assert allow2 is not None and "start_price_factor" in allow2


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


def test_pending_defaults_to_go_now_without_magic_phrases() -> None:
    """有待确认时默认开干：靠 Task 态，不靠「选这个」等口令正则。"""
    pick = "选这个：现价在过去 3 年价格区间的 20% 分位以下"
    assert not is_plan_confirm_utterance(pick, loose=True)  # 无 pending 不强行认
    assert is_go_now(pick, pending=PENDING_PLAN)
    lane, kind, allow, force = resolve_work_tool_gate(
        pick,
        existing_task_kind="strategy.ideate",
        pending=PENDING_PLAN,
    )
    assert force is True
    assert lane == "strategy"
    assert kind == "investigate"
    assert allow is not None
    assert "write_strategy_files" in allow
    assert "start_price_factor" in allow

    # 任意补准则也算确认
    assert is_go_now("按 20% 分位以下来", pending=PENDING_PLAN)
    # 明确 hold 才继续 ideate
    assert not is_go_now("先别跑，什么意思？", pending=PENDING_PLAN)
    hold_lane, hold_kind, hold_allow, _ = resolve_work_tool_gate(
        "先别跑，什么意思？",
        continues=True,
        existing_task_kind="strategy.ideate",
        pending=PENDING_PLAN,
    )
    assert hold_kind == "ideate"
    assert hold_allow is not None and "write_strategy_files" not in hold_allow


def test_gate_resumes_task_when_utterance_has_no_lane() -> None:
    """通病：本句推不出 lane 时须硬恢复 Task，不能只靠投影软提示。"""
    vague = "刚才那步好像不对"
    assert resolve_work_tool_gate(vague)[0] == ""
    lane, kind, allow, force = resolve_work_tool_gate(
        vague,
        existing_task_kind="strategy.author",
        pending="",
    )
    assert force is True
    assert lane == "strategy"
    assert kind == "investigate"
    assert allow is not None
    assert "write_strategy_files" in allow
    assert "start_price_factor" in allow

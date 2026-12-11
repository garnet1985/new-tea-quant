"""P1：结构化计划对象（plan 字段）schema 与合格判定。"""

from __future__ import annotations

from core.modules.agent.core.intents.work.plan_object import (
    build_plan,
    criterion_line_ok,
    parse_plan_obj,
    plan_obj_ok,
    plan_projection,
)

GOOD = "科技股中收盘价站上 20 日均线且当日成交额高于近 20 日均额，按默认止盈止损验证"


def test_parse_plan_obj_normalizes_and_drops_bogus():
    plan = parse_plan_obj(
        {
            "action": "propose_plan",
            "plan": {"kind": "test", "one_liner": GOOD, "pool": "科技股", "bogus": 1},
        }
    )
    assert plan is not None
    assert plan["kind"] == "test"
    assert plan["one_liner"] == GOOD
    assert plan["pool"] == "科技股"
    assert "bogus" not in plan


def test_parse_plan_obj_absent_vs_empty():
    # 未携带 plan → None（区别于「带了但不合格」）
    assert parse_plan_obj({"reply": "x"}) is None
    # 携带但为空 → 空对象（由 plan_obj_ok 判不合格）
    assert parse_plan_obj({"plan": {}}) == {}


def test_plan_obj_ok_rejects_echo_question_boilerplate():
    user = "你可以帮我想一个有关科技股的投资策略吗？"
    assert not plan_obj_ok({"one_liner": user}, user_text=user)
    assert not plan_obj_ok({"one_liner": "按你的要求先定一个可跑默认配置"})
    assert not plan_obj_ok({"one_liner": "短"})
    assert not plan_obj_ok({"one_liner": "这个策略算法是什么？"})
    assert plan_obj_ok({"one_liner": GOOD}, user_text="想一个科技股策略")


def test_build_plan_from_card_fields():
    plan = build_plan(kind="test", one_liner=GOOD)
    assert plan_obj_ok(plan)
    assert plan["kind"] == "test"
    # 非法 kind 归一为 test
    assert build_plan(kind="whatever", one_liner=GOOD)["kind"] == "test"


def test_plan_projection_lines():
    text = plan_projection(
        build_plan(
            kind="test",
            one_liner=GOOD,
            pool="科技股",
            defaults=["样本约300只"],
        )
    )
    assert "计划对象" in text
    assert GOOD in text
    assert "主题池：科技股" in text
    assert "样本约300只" in text
    assert plan_projection(None) == ""
    assert plan_projection({}) == ""


def test_criterion_line_ok_shared_with_card_path():
    assert criterion_line_ok(GOOD)
    assert not criterion_line_ok("你这个策略算法是什么？")
    assert not criterion_line_ok("")
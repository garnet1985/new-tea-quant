"""笼统提问定案：确认卡一句话结构闸 + pending 子分流弱兜底。"""

from __future__ import annotations

from core.modules.agent.core.intents.work.pending_nav import (
    INTENT_ABORT,
    INTENT_CLARIFY,
    INTENT_CONFIRM,
    INTENT_REVISE,
    classify_pending_regex,
)
from core.modules.agent.core.intents.work.reply_detect import (
    extract_plan_one_liner,
    plan_criterion_ok,
)
from core.modules.agent.core.intents.work_lanes import (
    PENDING_PLAN,
    is_pending_hold_utterance,
)


def _card(one: str) -> str:
    return (
        f"## 测试计划\n\n一句话：{one}\n\n"
        "- 样本：随机约 300 只\n\n"
        "**请回复「执行」开始。**\n"
    )


def test_reject_echo_user_question():
    user = "你可以帮我想一个有关科技股的投资策略吗？"
    assert not plan_criterion_ok(_card(user), user_text=user)


def test_reject_empty_boilerplate():
    assert not plan_criterion_ok(
        _card("按你的要求先定一个可跑默认配置"),
        user_text="想一个科技股策略",
    )


def test_reject_algorithm_question_as_line():
    q = "你这个策略算法是什么？"
    assert not plan_criterion_ok(_card(q), user_text=q)


def test_accept_concrete_rule():
    line = "科技股中收盘价站上 20 日均线且当日成交额高于近 20 日均额"
    assert plan_criterion_ok(_card(line), user_text="帮我想一个科技股策略")
    assert extract_plan_one_liner(_card(line)) == line


def test_accept_non_keyword_concrete_line():
    """结构闸：不再要求命中均线等关键词。"""
    line = "主题池内按动量排序取前 30，次日开盘买入持有 5 日"
    assert plan_criterion_ok(_card(line), user_text="帮我想一个策略")


def test_pending_hold_on_algorithm_ask():
    assert is_pending_hold_utterance("你这个策略算法是什么？")
    assert is_pending_hold_utterance("准则是什么意思")
    assert not is_pending_hold_utterance("执行")


def test_pending_nav_regex_intents():
    assert (
        classify_pending_regex("你这个策略算法是什么？", pending=PENDING_PLAN)
        == INTENT_CLARIFY
    )
    assert classify_pending_regex("执行", pending=PENDING_PLAN) == INTENT_CONFIRM
    assert (
        classify_pending_regex("换一个方案重新想", pending=PENDING_PLAN)
        == INTENT_REVISE
    )
    assert classify_pending_regex("先别跑了", pending=PENDING_PLAN) == INTENT_ABORT

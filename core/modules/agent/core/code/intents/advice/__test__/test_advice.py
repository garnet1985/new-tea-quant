"""advice：本地扫描 → 可选 call search → 固定邀请回复。"""

from __future__ import annotations

import pytest

from core.modules.agent.core.code.intents.advice.chains.decide_search import (
    AdviceDecideSearchChain,
    needs_external_search,
)
from core.modules.agent.core.code.intents.advice.chains.local_scan import (
    AdviceLocalScanChain,
)
from core.modules.agent.core.code.intents.advice.chains.reply import AdviceReplyChain
from core.modules.agent.core.code.intents.advice.run import run
from core.modules.agent.core.code.infra.loop.types import StepContext
from core.modules.agent.core.code.nav.advice import AdviceNavStep, route as advice_nav_route
from core.modules.agent.core.code.nav.patterns import is_own_idea_question
from core.modules.agent.core.code.nav.router import regex_route

from .cases import (
    ADVICE_NEED_SEARCH,
    ADVICE_NO,
    ADVICE_NO_SEARCH,
    ADVICE_YES,
)


def test_nav_fixed_to_local_scan():
    assert advice_nav_route() == "advice/local_scan"
    out = AdviceNavStep().run(StepContext(user_text="x", session_id="t"))
    assert out.status == "continue" and out.next == "advice/local_scan"


def test_local_scan_readonly_tools_and_continue():
    chain = AdviceLocalScanChain()
    assert chain.decide_policy() == "fixed"
    allowed = chain.resolve_allowed_tools(
        ["list_strategy_summaries", "web_search", "write_file"]
    )
    assert "list_strategy_summaries" in allowed
    assert "web_search" not in allowed
    out = chain.run(StepContext(user_text="想法", session_id="t"))
    assert out.status == "continue" and out.next == "advice/decide_search"


@pytest.mark.parametrize("text", ADVICE_NO_SEARCH)
def test_decide_no_search(text: str):
    assert not needs_external_search(text)
    out = AdviceDecideSearchChain().run(
        StepContext(user_text=text, session_id="t", short={"path": ["local_scan"]})
    )
    assert out.status == "continue" and out.next == "advice/reply"
    assert out.short_patch.get("need_search") is False


@pytest.mark.parametrize("text", ADVICE_NEED_SEARCH)
def test_decide_call_search(text: str):
    assert needs_external_search(text)
    out = AdviceDecideSearchChain().run(
        StepContext(user_text=text, session_id="t", short={"path": ["local_scan"]})
    )
    assert out.status == "call"
    assert out.call_intent == "search"
    assert out.return_to == "advice/reply"


def test_call_stops_when_not_following():
    text = ADVICE_NEED_SEARCH[0]
    out = run(text, session_id="t", follow_call=False)
    assert out.status == "call"
    assert out.return_to == "advice/reply"


def test_reply_invite_fixed():
    chain = AdviceReplyChain()
    assert chain.resolve_allowed_tools(["web_search"]) == frozenset()
    out = chain.run(
        StepContext(
            user_text="我有个想法",
            session_id="t",
            short={"path": ["local_scan", "decide_search"]},
        )
    )
    assert out.status == "done"
    assert out.output and "准则" in out.output
    assert "验证" in out.output or "扫描" in out.output


def test_run_no_search_ends_invite():
    out = run(ADVICE_NO_SEARCH[0], session_id="adv1")
    assert out.status == "done"
    assert out.output and "准则" in out.output
    assert out.short_patch.get("path")[-1] == "reply"


@pytest.mark.parametrize("text", ADVICE_YES)
def test_advice_yes_detector(text: str):
    assert is_own_idea_question(text), text


@pytest.mark.parametrize("text", ADVICE_NO)
def test_advice_no_detector(text: str):
    assert not is_own_idea_question(text), text


@pytest.mark.parametrize("text", ADVICE_YES)
def test_advice_yes_regex_route(text: str):
    assert regex_route(text).kind == "advice", text


@pytest.mark.parametrize("text", ADVICE_NO)
def test_advice_no_regex_route(text: str):
    assert regex_route(text).kind != "advice", text

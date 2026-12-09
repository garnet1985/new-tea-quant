"""identity：无分支、固定短介；用例见 cases.py。"""

from __future__ import annotations

import pytest

from core.modules.agent.core.code.intents.identity.chains.intro import IdentityIntroChain
from .cases import IDENTITY_NO, IDENTITY_YES
from core.modules.agent.core.code.infra.loop.types import StepContext
from core.modules.agent.core.code.nav.patterns import is_product_identity_question
from core.modules.agent.core.code.nav.router import regex_route


def test_identity_intro_fixed_no_tools():
    chain = IdentityIntroChain()
    assert chain.decide_policy() == "fixed"
    assert chain.resolve_allowed_tools(["web_search", "list_strategy_summaries"]) == frozenset()
    out = chain.run(StepContext(user_text="NTQ是什么", session_id="t"))
    assert out.status == "done"
    assert out.output and "新茶" in out.output and "NTQ" in out.output


@pytest.mark.parametrize("text", IDENTITY_YES)
def test_identity_yes_detector(text: str):
    assert is_product_identity_question(text), text


@pytest.mark.parametrize("text", IDENTITY_NO)
def test_identity_no_detector(text: str):
    assert not is_product_identity_question(text), text


@pytest.mark.parametrize("text", IDENTITY_YES)
def test_identity_yes_regex_route(text: str):
    assert regex_route(text).kind == "identity", text


@pytest.mark.parametrize("text", IDENTITY_NO)
def test_identity_no_regex_route(text: str):
    assert regex_route(text).kind != "identity", text

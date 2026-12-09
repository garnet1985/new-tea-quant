"""explain：四支路 + call search 兜底。"""

from __future__ import annotations

import pytest

from core.modules.agent.core.code.intents.explain.classify import (
    BRANCH_CODE,
    BRANCH_CONCEPT,
    BRANCH_EXTERNAL,
    BRANCH_REPORT,
    classify_branch,
)
from core.modules.agent.core.code.intents.explain.run import run
from core.modules.agent.core.code.nav.explain import ExplainNavStep, route

from .cases import (
    EXPLAIN_CODE,
    EXPLAIN_CODE_INSUFFICIENT,
    EXPLAIN_CONCEPT,
    EXPLAIN_CONCEPT_INSUFFICIENT,
    EXPLAIN_EXTERNAL,
    EXPLAIN_REPORT_ENOUGH,
    EXPLAIN_REPORT_NEED_SEARCH,
)


@pytest.mark.parametrize("text", EXPLAIN_EXTERNAL)
def test_external_call_search(text: str):
    assert classify_branch(text) == BRANCH_EXTERNAL
    assert route(text) == "call:search"
    stopped = run(text, session_id="e1", follow_call=False)
    assert stopped.status == "call" and stopped.call_intent == "search"
    assert stopped.return_to == "explain/reply"
    followed = run(text, session_id="e1b", follow_call=True)
    assert followed.status == "done" and followed.output


@pytest.mark.parametrize("text", EXPLAIN_CONCEPT)
def test_concept_to_reply(text: str):
    assert classify_branch(text) == BRANCH_CONCEPT
    out = run(text, session_id="e2")
    assert out.status == "done"
    assert out.output
    assert "guided_template" not in (out.short_patch or {}).get("path", [])


@pytest.mark.parametrize("text", EXPLAIN_CONCEPT_INSUFFICIENT)
def test_concept_insufficient_call(text: str):
    stopped = run(
        text, session_id="e3", extras={"wiki_enough": False}, follow_call=False
    )
    assert stopped.status == "call" and stopped.call_intent == "search"
    assert stopped.return_to == "explain/reply"


@pytest.mark.parametrize("text", EXPLAIN_REPORT_ENOUGH)
def test_report_enough_guided(text: str):
    assert classify_branch(text) == BRANCH_REPORT
    out = run(text, session_id="e4", extras={"wiki_hit": True})
    assert out.status == "done"
    assert out.short_patch.get("use_guided_template") is True


@pytest.mark.parametrize("text", EXPLAIN_REPORT_NEED_SEARCH)
def test_report_call_search(text: str):
    assert classify_branch(text) == BRANCH_REPORT
    stopped = run(
        text,
        session_id="e5",
        extras={"wiki_enough": False},
        follow_call=False,
    )
    assert stopped.status == "call"
    assert stopped.call_intent == "search"
    assert stopped.return_to == "explain/guided_template"

    followed = run(
        text,
        session_id="e5b",
        extras={"wiki_enough": False},
        follow_call=True,
    )
    assert followed.status == "done"
    assert followed.short_patch.get("use_guided_template") is True


@pytest.mark.parametrize("text", EXPLAIN_CODE)
def test_code_to_reply(text: str):
    assert classify_branch(text) == BRANCH_CODE
    assert route(text) == "explain/gather_code"
    out = run(text, session_id="e6")
    assert out.status == "done"
    assert out.output


@pytest.mark.parametrize("text", EXPLAIN_CODE_INSUFFICIENT)
def test_code_insufficient_call(text: str):
    stopped = run(
        text, session_id="e7", extras={"wiki_enough": False}, follow_call=False
    )
    assert stopped.status == "call" and stopped.call_intent == "search"
    assert stopped.return_to == "explain/reply"


def test_nav_step_external():
    from core.modules.agent.core.code.infra.loop.types import StepContext

    out = ExplainNavStep().run(
        StepContext(user_text=EXPLAIN_EXTERNAL[0], session_id="n")
    )
    assert out.status == "call"
    assert out.call_intent == "search"

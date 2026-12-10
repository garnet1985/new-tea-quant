"""explain：四支路 + call search 兜底。"""

from __future__ import annotations

import pytest

from core.modules.agent.core.intents.explain.classify import (
    BRANCH_CODE,
    BRANCH_CONCEPT,
    BRANCH_EXTERNAL,
    BRANCH_REPORT,
    classify_branch,
)
from core.modules.agent.core.intents.explain.run import run
from core.modules.agent.core.nav.explain import ExplainNavStep, route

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
    from core.modules.agent.core.infra.loop.types import StepContext

    out = ExplainNavStep().run(
        StepContext(user_text=EXPLAIN_EXTERNAL[0], session_id="n")
    )
    assert out.status == "call"
    assert out.call_intent == "search"


def test_gather_concept_invokes_knowledge(monkeypatch):
    from core.modules.agent.core.infra.loop.types import StepContext
    from core.modules.agent.core.intents.explain.chains import gather as mod
    from core.modules.agent.core.intents.explain.chains.gather import (
        ExplainGatherConceptChain,
    )

    calls = []

    def fake_invoke(step, catalog, name, arguments=None, *, short=None):
        calls.append(name)
        if name == "search_knowledge":
            return {
                "ok": True,
                "denied": False,
                "name": name,
                "result": {
                    "ok": True,
                    "hits": [
                        {
                            "path": "wiki/strategy/config_strategy_settings.md",
                            "text": "策略 settings SSOT 在模块 strategy；USER_GUIDE",
                        }
                    ],
                },
                "error": None,
            }
        if name == "read_file":
            return {
                "ok": True,
                "denied": False,
                "name": name,
                "result": {
                    "ok": True,
                    "content": "# Strategy USER_GUIDE\n怎么配 settings",
                },
                "error": None,
            }
        return {
            "ok": True,
            "denied": False,
            "name": name,
            "result": {"ok": True},
            "error": None,
        }

    monkeypatch.setattr(mod, "invoke_allowed", fake_invoke)
    out = ExplainGatherConceptChain().run(
        StepContext(user_text="怎么配置策略 settings", session_id="g1")
    )
    assert "search_knowledge" in calls
    assert out.short_patch.get("wiki_enough") is True
    assert out.short_patch.get("explain_hits")


def test_reply_uses_explain_hits():
    from core.modules.agent.core.infra.loop.types import StepContext
    from core.modules.agent.core.intents.explain.chains.reply import ExplainReplyChain

    out = ExplainReplyChain().run(
        StepContext(
            user_text="夏普怎么算",
            session_id="r1",
            short={
                "path": ["gather_concept"],
                "explain_hits": [
                    {
                        "source": "wiki",
                        "path": "a.md",
                        "text": "日频盯市夏普",
                    }
                ],
            },
        )
    )
    assert "日频盯市夏普" in (out.output or "")
    assert "依据本机材料" in (out.output or "")


def test_gather_report_prefers_task_strategy(monkeypatch):
    from core.modules.agent.core.infra.loop.types import StepContext
    from core.modules.agent.core.infra.memory import task_memory as tm
    from core.modules.agent.core.intents.explain.chains import gather as mod
    from core.modules.agent.core.intents.explain.chains.gather import (
        ExplainGatherReportChain,
    )

    sid = "e_report_task"
    tm.open_task(sid, kind="strategy.author", goal="回测均线")
    tm.patch_task(sid, binding_updates={"strategy_key": "ma_cross"})
    seen = {}

    def fake_invoke(step, catalog, name, arguments=None, *, short=None):
        if name == "list_strategy_summaries":
            return {
                "ok": True,
                "denied": False,
                "name": name,
                "result": {
                    "ok": True,
                    "summaries": [
                        {"key": "other_first", "name": "other_first"},
                        {"key": "ma_cross", "name": "ma_cross"},
                    ],
                },
                "error": None,
            }
        if name == "read_report":
            seen["key"] = (arguments or {}).get("key")
            return {
                "ok": True,
                "denied": False,
                "name": name,
                "result": {"ok": True, "summary": "ma_cross 回撤 12%"},
                "error": None,
            }
        return {
            "ok": True,
            "denied": False,
            "name": name,
            "result": {"ok": True},
            "error": None,
        }

    monkeypatch.setattr(mod, "invoke_allowed", fake_invoke)
    out = ExplainGatherReportChain().run(
        StepContext(user_text="读一下这份报告", session_id=sid)
    )
    assert seen.get("key") == "ma_cross"
    hits = out.short_patch.get("explain_hits") or []
    assert any("ma_cross" in str(h.get("text") or "") for h in hits)

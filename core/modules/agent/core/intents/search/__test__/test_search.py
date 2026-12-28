"""search：in_app / out_of_app + 够不够 → web。"""

from __future__ import annotations

import pytest

from core.modules.agent.core.intents.search.classify import (
    BRANCH_IN,
    BRANCH_OUT,
    classify_branch,
)
from core.modules.agent.core.intents.search.chains.local_lookup import (
    LocalLookupChain,
)
from core.modules.agent.core.intents.search.chains.web_search import WebSearchChain
from core.modules.agent.core.intents.search.run import run
from core.modules.agent.core.infra.loop.types import StepContext
from core.modules.agent.core.nav.search import SearchNavStep, route

from core.modules.agent.evaluate.intent.search import (
    SEARCH_IN_APP,
    SEARCH_LOCAL_ENOUGH,
    SEARCH_LOCAL_MISS,
    SEARCH_OUT_OF_APP,
)

_STUB_WEB_HIT = {"text": "stub web hit"}


@pytest.mark.parametrize("text", SEARCH_OUT_OF_APP)
def test_out_of_app_goes_web(text: str):
    assert classify_branch(text) == BRANCH_OUT
    assert route(text) == "search/web_search"
    out = run(text, session_id="s1", extras={"web_hit": _STUB_WEB_HIT})
    assert out.status == "done"
    assert "web_search" in (out.short_patch or {}).get("path", [])


@pytest.mark.parametrize("text", SEARCH_IN_APP)
def test_in_app_classify(text: str):
    assert classify_branch(text) == BRANCH_IN
    assert route(text) == "search/local_lookup"


@pytest.mark.parametrize("text", SEARCH_LOCAL_ENOUGH)
def test_local_enough_skips_web(text: str):
    out = run(text, session_id="s2", extras={"local_enough": True})
    assert out.status == "done"
    path = out.short_patch.get("path") or []
    assert "local_lookup" in path
    assert "web_search" not in path


@pytest.mark.parametrize("text", SEARCH_LOCAL_MISS)
def test_local_miss_then_web(text: str):
    out = run(
        text,
        session_id="s3",
        extras={"local_enough": False, "web_hit": _STUB_WEB_HIT},
    )
    assert out.status == "done"
    path = out.short_patch.get("path") or []
    assert "local_lookup" in path and "web_search" in path


def test_tool_policies():
    local = LocalLookupChain()
    web = WebSearchChain()
    assert "list_strategy_summaries" in local.resolve_allowed_tools(
        ["list_strategy_summaries", "web_search", "write_file"]
    )
    assert "write_file" not in local.resolve_allowed_tools(
        ["list_strategy_summaries", "write_file"]
    )
    assert web.resolve_allowed_tools(["web_search", "read_url", "write_file"]) == (
        frozenset({"web_search", "read_url"})
    )


def test_nav_step():
    out = SearchNavStep().run(
        StepContext(user_text=SEARCH_OUT_OF_APP[0], session_id="n")
    )
    assert out.next == "search/web_search"


def test_local_lookup_invokes_knowledge(monkeypatch):
    from core.modules.agent.core.intents.search.chains import local_lookup as mod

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
                            "path": "wiki/strategy/strategy_portfolio.md",
                            "text": "夏普怎么算",
                            "score": 120,
                        }
                    ],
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
    out = LocalLookupChain().run(
        StepContext(user_text="夏普怎么算", session_id="t")
    )
    assert "search_knowledge" in calls
    assert out.short_patch.get("local_enough") is True
    assert out.short_patch.get("local_hits")


def test_local_lookup_deny_write_not_called(monkeypatch):
    from core.modules.agent.core.infra.loop.invoke import invoke_allowed
    from core.modules.agent.core.tools.tool_catalog import ToolCatalog

    short: dict = {}
    catalog = ToolCatalog()
    out = invoke_allowed(
        LocalLookupChain(), catalog, "write_file", {}, short=short
    )
    assert out["denied"] is True


def test_web_search_spot_quote(monkeypatch):
    from core.modules.agent.core.intents.search.chains import web_search as mod

    def fake_invoke(step, catalog, name, arguments=None, *, short=None):
        assert name == "get_spot_quote"
        return {
            "ok": True,
            "denied": False,
            "name": name,
            "result": {"ok": True, "symbol": "招商银行", "price": 30.1},
            "error": None,
        }

    monkeypatch.setattr(mod, "invoke_allowed", fake_invoke)
    out = WebSearchChain().run(
        StepContext(user_text="招商银行现在实时股价多少钱", session_id="q")
    )
    assert out.short_patch.get("web_hits")
    reply = run(
        "招商银行现在实时股价多少钱",
        session_id="q2",
        extras={"web_hit": {"symbol": "招商银行", "price": 30.1}},
    )
    assert reply.status == "done"
    assert reply.output


def test_resolve_web_query_uses_prior_turn(tmp_path, monkeypatch):
    from core.modules.agent.core.infra.memory import session_store as store
    from core.modules.agent.core.intents.search.chains.web_search import (
        resolve_web_query,
    )

    monkeypatch.setattr(store, "sessions_root", lambda: tmp_path / "sessions")
    sid = "web_prior"
    store.append_turn(
        user="深发展现在股价多少",
        reply="未找到报价",
        channel="ntq",
        handoff=False,
        session_id=sid,
    )
    q, hint = resolve_web_query("现在价多少", session_id=sid)
    assert "深发展" in q or hint == "深发展"
    assert hint == "深发展" or "深发展" in q


def test_reply_composes_from_short():
    from core.modules.agent.core.intents.search.chains.reply import SearchReplyChain

    out = SearchReplyChain().run(
        StepContext(
            user_text="x",
            session_id="r",
            short={
                "path": ["local_lookup", "decide_enough"],
                "local_enough": True,
                "local_hits": [
                    {
                        "source": "wiki",
                        "path": "a.md",
                        "text": "hello",
                    }
                ],
            },
        )
    )
    assert "本机查到" in (out.output or "")
    assert "a.md" in (out.output or "")

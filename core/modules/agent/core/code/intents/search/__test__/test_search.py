"""search：in_app / out_of_app + 够不够 → web。"""

from __future__ import annotations

import pytest

from core.modules.agent.core.code.intents.search.classify import (
    BRANCH_IN,
    BRANCH_OUT,
    classify_branch,
)
from core.modules.agent.core.code.intents.search.chains.local_lookup import (
    LocalLookupChain,
)
from core.modules.agent.core.code.intents.search.chains.web_search import WebSearchChain
from core.modules.agent.core.code.intents.search.run import run
from core.modules.agent.core.code.infra.loop.types import StepContext
from core.modules.agent.core.code.nav.search import SearchNavStep, route

from .cases import (
    SEARCH_IN_APP,
    SEARCH_LOCAL_ENOUGH,
    SEARCH_LOCAL_MISS,
    SEARCH_OUT_OF_APP,
)


@pytest.mark.parametrize("text", SEARCH_OUT_OF_APP)
def test_out_of_app_goes_web(text: str):
    assert classify_branch(text) == BRANCH_OUT
    assert route(text) == "search/web_search"
    out = run(text, session_id="s1")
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
    out = run(text, session_id="s3", extras={"local_enough": False})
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

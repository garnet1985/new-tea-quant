"""公开 API 烟雾：tools/nav 已迁入；run 尚未接 loop。"""

import pytest

from core.modules.agent import Agent
from core.modules.agent.contracts import AgentError
from core.modules.agent.core.code.nav.router import regex_route
from core.modules.agent.core.code.tools.policy import resolve_tools


def test_list_tools_nonempty():
    tools = Agent.list_tools()
    assert len(tools) >= 1
    assert any(t.name == "web_search" for t in tools)


def test_run_not_wired():
    with pytest.raises(AgentError, match="agent_legacy"):
        Agent.run("hello")


def test_nav_root_regex_smoke():
    r = regex_route("NTQ是什么")
    assert r.kind == "identity"


def test_tool_policy_include_exclude():
    catalog = ["web_search", "read_url", "write_file"]
    assert resolve_tools({"include": ["web_search"]}, catalog=catalog) == frozenset(
        {"web_search"}
    )
    assert resolve_tools(
        {"all": True, "exclude": ["write_file"]}, catalog=catalog
    ) == frozenset({"web_search", "read_url"})
    assert resolve_tools({}, catalog=catalog) == frozenset()

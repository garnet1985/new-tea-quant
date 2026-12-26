"""公开 API 烟雾：tools / nav / Agent.run / start_run。"""

from __future__ import annotations

from core.modules.agent import Agent
from core.modules.agent.core.nav.router import regex_route
from core.modules.agent.core.tools.policy import resolve_tools


def test_list_tools_nonempty():
    tools = Agent.list_tools()
    assert len(tools) >= 1
    assert any(t.name == "web_search" for t in tools)


def test_run_uses_pipeline(monkeypatch):
    from core.modules.agent.core import runtime as rt_mod

    class FakeLoop:
        def run(self, content, *, session_id=None, provider_id=None):
            return {
                "reply": f"echo:{content}",
                "handoff": False,
                "mode": "ask",
                "catfood_spent": 0.0,
                "balance": None,
            }

    monkeypatch.setattr(rt_mod.AgentRuntime, "__init__", lambda self: None)
    rt = rt_mod.AgentRuntime()
    rt._catalog = None
    rt._loop = FakeLoop()
    monkeypatch.setattr(Agent, "_runtime", rt)
    out = Agent.run("hello", session_id="api1")
    assert out["reply"] == "echo:hello"
    assert out["mode"] == "ask"


def test_start_run_returns_turn_id(monkeypatch):
    from core.modules.agent.core import runtime as rt_mod

    class FakeLoop:
        def run(self, content, *, session_id=None, provider_id=None):
            return {
                "reply": "done",
                "handoff": False,
                "mode": "ask",
                "catfood_spent": 0.0,
                "balance": None,
            }

    monkeypatch.setattr(rt_mod.AgentRuntime, "__init__", lambda self: None)
    rt = rt_mod.AgentRuntime()
    rt._catalog = None
    rt._loop = FakeLoop()
    monkeypatch.setattr(Agent, "_runtime", rt)

    started = Agent.start_run("hi", session_id="api_async")
    assert started.get("turnId")
    assert started.get("status") in {"running", "completed"}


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


def test_run_identity_smoke(tmp_path, monkeypatch):
    """真 RunLoop：身份短介（无 LLM）。"""
    from core.modules.agent.core import pipeline as pipe_mod
    from core.modules.agent.core.infra.memory import session_store as store
    from core.modules.agent.core.infra.provider.provider import Provider
    from core.modules.agent.core.policy.conf import PRODUCT_PROVIDER_ID

    monkeypatch.setattr(store, "sessions_root", lambda: tmp_path / "sessions")
    monkeypatch.setattr(
        pipe_mod,
        "resolve_provider",
        lambda _pid=None: Provider(
            id=PRODUCT_PROVIDER_ID, available=True, unavailable_reason=""
        ),
    )
    monkeypatch.setattr(
        pipe_mod,
        "prepare_turn_memory",
        lambda *_a, **_k: {"branch": "business", "compacted": False},
    )
    def _present(_user, outcome, **_k):
        return outcome.get("reply") if isinstance(outcome, dict) else str(outcome)

    monkeypatch.setattr(pipe_mod, "present_outcome", _present)
    # regex 身份，避免 classifier 打模型
    monkeypatch.setenv("NTQ_AGENT_NAVIGATOR_MODE", "regex")

    out = Agent.run("NTQ是什么", session_id="smoke_id")
    assert out.get("reply")
    assert "NTQ" in out["reply"] or "新茶" in out["reply"]
    assert out.get("mode") in {"ask", "work"}


def test_run_strategy_plan_smoke(tmp_path, monkeypatch):
    """真 RunLoop：策略制定先出计划卡。"""
    from core.modules.agent.core import pipeline as pipe_mod
    from core.modules.agent.core.infra.memory import session_store as store
    from core.modules.agent.core.infra.provider.provider import Provider
    from core.modules.agent.core.policy.conf import PRODUCT_PROVIDER_ID

    userspace = tmp_path / "userspace"
    strategies = userspace / "strategies"
    extension = userspace / "extension"
    strategies.mkdir(parents=True)
    extension.mkdir(parents=True)
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.path.get_userspace_root",
        lambda: userspace,
    )
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.path.get_strategies_root",
        lambda: strategies,
    )
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.path.get_extension_root",
        lambda: extension,
    )
    monkeypatch.setattr(store, "sessions_root", lambda: tmp_path / "sessions")
    monkeypatch.setattr(
        pipe_mod,
        "resolve_provider",
        lambda _pid=None: Provider(
            id=PRODUCT_PROVIDER_ID, available=True, unavailable_reason=""
        ),
    )
    monkeypatch.setattr(
        pipe_mod,
        "prepare_turn_memory",
        lambda *_a, **_k: {"branch": "business", "compacted": False},
    )
    monkeypatch.setattr(
        pipe_mod,
        "present_outcome",
        lambda user_text, outcome, **_k: (
            outcome.get("reply") if isinstance(outcome, dict) else str(outcome)
        ),
    )
    monkeypatch.setenv("NTQ_AGENT_NAVIGATOR_MODE", "regex")

    out = Agent.run("帮我写一个均线策略并回测", session_id="smoke_plan")
    assert out.get("reply")
    assert "策略计划" in out["reply"]

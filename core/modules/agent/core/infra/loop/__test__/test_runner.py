"""loop.runner：root queue → intent 调度。"""

from __future__ import annotations

from core.modules.agent.core.infra.loop.runner import run_until_output
from core.modules.agent.core.infra.loop.types import StepResult
from core.modules.agent.core.runtime import AgentRuntime


def test_runner_identity_turn(monkeypatch):
    from core.modules.agent.core.infra.loop import runner as mod
    from core.modules.agent.core.infra.loop.types import StepContext

    def fake_root(self, ctx: StepContext) -> StepResult:
        return StepResult(
            status="continue",
            next="intent/identity",
            short_patch={
                "root_queue": ["identity"],
                "root_kind": "identity",
                "tone": "neutral",
            },
            summary="nav/root → identity",
        )

    monkeypatch.setattr(mod._ROOT.__class__, "run", fake_root)

    def fake_identity(text, *, session_id, extras=None, short=None):
        return StepResult(
            status="done",
            output="我是新茶 NTQ。",
            summary="identity/intro",
            short_patch={"intent": "identity", "path": ["intro"]},
        )

    monkeypatch.setattr(
        mod,
        "_intent_runners",
        lambda: {"identity": fake_identity, "unknown": fake_identity},
    )
    out = run_until_output(
        user_text="你是谁",
        session_id="r1",
        provider_id="ntq",
    )
    assert out.status == "done"
    assert "NTQ" in (out.output or "")


def test_runner_multi_queue_concat(monkeypatch):
    from core.modules.agent.core.infra.loop import runner as mod
    from core.modules.agent.core.infra.loop.types import StepContext

    def fake_root(self, ctx: StepContext) -> StepResult:
        return StepResult(
            status="continue",
            next="intent/explain",
            short_patch={
                "root_queue": ["explain", "work"],
                "root_kind": "explain",
                "tone": "neutral",
            },
            summary="nav/root → explain",
        )

    monkeypatch.setattr(mod._ROOT.__class__, "run", fake_root)

    def fake_explain(
        text, *, session_id, extras=None, billing=None, provider_id=""
    ):
        return StepResult(
            status="done",
            output="先解释概念。",
            summary="explain",
            short_patch={"intent": "explain"},
        )

    def fake_work(
        text, *, session_id, extras=None, short=None, billing=None, provider_id=""
    ):
        return StepResult(
            status="done",
            output="再执行工作。",
            summary="work",
            short_patch={"intent": "work"},
        )

    monkeypatch.setattr(
        mod,
        "_intent_runners",
        lambda: {
            "explain": fake_explain,
            "work": fake_work,
            "unknown": fake_explain,
        },
    )
    out = run_until_output(
        user_text="解释后再帮我做",
        session_id="r2",
        provider_id="ntq",
    )
    assert out.status == "done"
    assert "解释" in (out.output or "")
    assert "工作" in (out.output or "")


def test_runtime_run_uses_pipeline(monkeypatch):
    from core.modules.agent.core import runtime as rt_mod

    class FakeLoop:
        def run(self, content, *, session_id=None, provider_id=None):
            return {
                "reply": "ok-reply",
                "handoff": False,
                "mode": "ask",
                "catfood_spent": 0.0,
                "balance": None,
            }

    monkeypatch.setattr(rt_mod.AgentRuntime, "__init__", lambda self: None)
    rt = AgentRuntime()
    rt._loop = FakeLoop()
    payload = rt.run("hi", session_id="rt1")
    assert payload["reply"] == "ok-reply"
    assert payload["mode"] == "ask"

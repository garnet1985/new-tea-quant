"""turn_id 透传 + settle/abort 覆盖气泡猫粮。"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Sequence
from unittest.mock import MagicMock

import pytest

from core.infra.ai.contracts import CompleteResult
from core.modules.agent.contracts import AgentError
from core.modules.agent.core.policy.conf import PRODUCT_PROVIDER_ID
from core.modules.agent.core.infra.llm import complete as complete_mod
from core.modules.agent.core.infra.llm.turn_context import (
    get_turn_id,
    reset_turn_id,
    set_turn_id,
)
from core.modules.agent.core import pipeline as pipe_mod
from core.modules.agent.core.pipeline import RunLoop


def test_ask_injects_turn_id_from_billing(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}

    def fake_complete_result(
        messages: Sequence[Mapping[str, str]],
        *,
        provider_id: str,
        max_tokens: int = 2048,
        temperature: float = 0.2,
        timeout_seconds=None,
        extra_body=None,
    ) -> CompleteResult:
        seen["extra_body"] = extra_body
        return CompleteResult(
            reply="ok",
            provider_id=PRODUCT_PROVIDER_ID,
            model="glm-4-flash",
            ntq={"catfood_spent": 0.05, "balance": 9.0},
        )

    monkeypatch.setattr(complete_mod, "complete_result", fake_complete_result)
    billing: Dict[str, Any] = {"catfood_spent": 0.0, "turn_id": "tid-ask-1"}
    reply = complete_mod.ask(
        [{"role": "user", "content": "hi"}],
        provider_id=PRODUCT_PROVIDER_ID,
        ntq_phase="act",
        ntq_intent="explain",
        billing=billing,
    )
    assert reply == "ok"
    ntq = (seen.get("extra_body") or {}).get("ntq") or {}
    assert ntq.get("turn_id") == "tid-ask-1"
    assert ntq.get("phase") == "act"
    assert billing["catfood_spent"] == 0.05
    assert billing["ask_count"] == 1
    step = billing["ask_log"][0]
    assert step["phase"] == "act"
    assert step["intent"] == "explain"
    assert step["prompt_chars"] == len("hi")
    assert step["reply_chars"] == len("ok")
    assert step["catfood_preview"] == 0.05


def test_apply_turn_settlement_overrides_preview() -> None:
    billing: Dict[str, Any] = {"catfood_spent": 1.23, "balance": 1.0}
    complete_mod.apply_turn_settlement(
        billing,
        {"ok": True, "catfood_spent": 0.4, "balance": 8.5},
        aborted=False,
    )
    assert billing["catfood_spent"] == 0.4
    assert billing["balance"] == 8.5
    complete_mod.apply_turn_settlement(
        billing,
        {"ok": True, "catfood_spent": 9.0, "balance": 0.1},
        aborted=True,
    )
    assert billing["catfood_spent"] == 0.0


def test_run_settles_on_success(monkeypatch: pytest.MonkeyPatch) -> None:
    settle_calls: List[Dict[str, Any]] = []

    class FakeProvider:
        id = PRODUCT_PROVIDER_ID
        available = True
        unavailable_reason = ""

    monkeypatch.setattr(pipe_mod, "resolve_provider", lambda _pid=None: FakeProvider())
    monkeypatch.setattr(
        pipe_mod,
        "prepare_turn_memory",
        lambda *_a, **_k: {"branch": "business", "compacted": False},
    )
    from core.modules.agent.core.infra.loop.types import StepResult

    monkeypatch.setattr(
        pipe_mod,
        "run_until_output",
        lambda **_k: StepResult(
            status="done",
            output="你好，我是 NTQ",
            summary="identity/intro",
            short_patch={"intent": "identity", "root_queue": ["identity"]},
        ),
    )
    monkeypatch.setattr(
        pipe_mod, "present_outcome", lambda *_a, **_k: "你好，我是 NTQ"
    )
    monkeypatch.setattr(pipe_mod, "append_turn", lambda **_k: None)

    mc = pytest.importorskip("userspace.modules.ntq_external.ai.member_channel")
    import userspace.modules.ntq_external.gate as gate

    monkeypatch.setattr(gate, "is_enabled", lambda: True)
    monkeypatch.setattr(mc, "member_token", lambda: "tok")

    def fake_settle(turn_id: str, *, question: str = "", outcome: str = "ok", intent: str = ""):
        settle_calls.append(
            {
                "turn_id": turn_id,
                "question": question,
                "outcome": outcome,
                "intent": intent,
            }
        )
        return {
            "ok": True,
            "catfood_spent": 0.37,
            "balance": 10.0,
            "tokens": 100,
            "request_count": 1,
        }

    monkeypatch.setattr(mc, "settle_turn", fake_settle, raising=False)
    monkeypatch.setattr(mc, "abort_turn", lambda *a, **k: {"ok": True}, raising=False)

    catalog = MagicMock()
    out = RunLoop(catalog).run("你是谁")
    assert out["reply"] == "你好，我是 NTQ"
    assert out["catfood_spent"] == 0.37
    assert len(settle_calls) == 1
    assert settle_calls[0]["question"] == "你是谁"
    assert settle_calls[0]["intent"] == "identity"
    assert settle_calls[0]["turn_id"]


def test_run_aborts_on_agent_error(monkeypatch: pytest.MonkeyPatch) -> None:
    abort_calls: List[Dict[str, Any]] = []

    class FakeProvider:
        id = PRODUCT_PROVIDER_ID
        available = True
        unavailable_reason = ""

    monkeypatch.setattr(pipe_mod, "resolve_provider", lambda _pid=None: FakeProvider())
    monkeypatch.setattr(
        pipe_mod,
        "prepare_turn_memory",
        lambda *_a, **_k: {"branch": "business", "compacted": False},
    )

    def boom(**_k):
        raise AgentError("远端挂了")

    monkeypatch.setattr(pipe_mod, "run_until_output", boom)

    mc = pytest.importorskip("userspace.modules.ntq_external.ai.member_channel")
    import userspace.modules.ntq_external.gate as gate

    monkeypatch.setattr(gate, "is_enabled", lambda: True)
    monkeypatch.setattr(mc, "member_token", lambda: "tok")

    def fake_abort(turn_id: str, *, question: str = "", outcome: str = "error", intent: str = ""):
        abort_calls.append(
            {
                "turn_id": turn_id,
                "question": question,
                "outcome": outcome,
                "intent": intent,
            }
        )
        return {"ok": True, "catfood_spent": 0.0, "balance": 10.0}

    monkeypatch.setattr(mc, "abort_turn", fake_abort, raising=False)
    monkeypatch.setattr(mc, "settle_turn", lambda *a, **k: {"ok": True}, raising=False)

    with pytest.raises(AgentError, match="远端挂了"):
        RunLoop(MagicMock()).run("帮我回测")
    assert len(abort_calls) == 1
    assert abort_calls[0]["outcome"] == "error"


def test_turn_context_roundtrip() -> None:
    assert get_turn_id() == ""
    tok = set_turn_id("abc-123")
    assert get_turn_id() == "abc-123"
    reset_turn_id(tok)
    assert get_turn_id() == ""

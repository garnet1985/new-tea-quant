"""C0：每步 LLM 轨迹与汇总。"""

from __future__ import annotations

from typing import Any, Dict, Mapping, Sequence

import pytest

from core.infra.ai.contracts import CompleteResult
from core.modules.agent_legacy.core.code.conf.conf import PRODUCT_PROVIDER_ID
from core.modules.agent_legacy.core.code.executor.shared import complete as complete_mod
from core.modules.agent_legacy.core.code.executor.shared.llm_trace import (
    format_llm_trace,
    message_chars,
    summarize_llm_trace,
)


def test_message_chars_sums_content() -> None:
    assert (
        message_chars(
            [
                {"role": "system", "content": "abc"},
                {"role": "user", "content": "你好"},
            ]
        )
        == 5
    )


def test_ask_records_usage_and_chars(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_complete_result(
        messages: Sequence[Mapping[str, Any]],
        *,
        provider_id: str,
        max_tokens: int = 2048,
        temperature: float = 0.2,
        timeout_seconds=None,
        extra_body=None,
    ) -> CompleteResult:
        return CompleteResult(
            reply="短回复",
            provider_id=PRODUCT_PROVIDER_ID,
            model="glm-4-flash",
            ntq={"catfood_spent": 0.02, "balance": 9.0},
            usage={"prompt_tokens": 100, "completion_tokens": 10, "total_tokens": 110},
        )

    monkeypatch.setattr(complete_mod, "complete_result", fake_complete_result)
    billing: Dict[str, Any] = {"catfood_spent": 0.0, "turn_id": "tid-trace"}
    messages = [
        {"role": "system", "content": "sys" * 10},
        {"role": "user", "content": "帮我回测"},
    ]
    complete_mod.ask(
        messages,
        provider_id=PRODUCT_PROVIDER_ID,
        ntq_phase="act",
        ntq_intent="worker",
        billing=billing,
    )
    assert billing["ask_count"] == 1
    step = billing["ask_log"][0]
    assert step["phase"] == "act"
    assert step["intent"] == "worker"
    assert step["prompt_chars"] == message_chars(messages)
    assert step["reply_chars"] == len("短回复")
    assert step["usage"]["total_tokens"] == 110
    assert step["catfood_preview"] == 0.02
    assert step["model"] == "glm-4-flash"

    # 第二步 present
    complete_mod.ask(
        [{"role": "user", "content": "x" * 50}],
        provider_id=PRODUCT_PROVIDER_ID,
        ntq_phase="act",
        ntq_intent="present",
        billing=billing,
    )
    trace = summarize_llm_trace(billing)
    assert trace["ask_count"] == 2
    assert trace["by_intent"]["worker"]["count"] == 1
    assert trace["by_intent"]["present"]["count"] == 1
    assert trace["total_tokens"] == 220
    assert "worker×1" in format_llm_trace(trace)
    assert "present×1" in format_llm_trace(trace)


def test_summarize_includes_route_and_flags() -> None:
    from core.modules.agent_legacy.core.code.executor.shared.llm_trace import (
        note_route_flag,
    )

    billing: Dict[str, Any] = {
        "ask_count": 0,
        "ask_log": [],
        "_route": {
            "kind": "work",
            "queue": ["work"],
            "tone": "neutral",
            "source": "regex",
        },
    }
    note_route_flag(billing, "confirm_idle")
    trace = summarize_llm_trace(billing)
    assert trace["route"]["kind"] == "work"
    assert trace["route_flags"]["confirm_idle"] is True
    line = format_llm_trace(trace)
    assert "route=work←regex" in line
    assert "confirm_idle" in line

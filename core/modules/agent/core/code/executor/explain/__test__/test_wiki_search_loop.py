"""wiki 查找循环：步数用尽坦诚收束，不盲目 handoff。"""

from __future__ import annotations

from typing import Any, Dict, List

import pytest

from core.modules.agent.core.code.executor.explain import pipeline as explain_pipe
from core.modules.agent.core.code.tools.tool_catalog import ToolCatalog


@pytest.fixture()
def tiny_steps(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(explain_pipe, "EXPLAIN_MAX_STEPS", 2)


def test_wiki_exhaust_returns_honest_reply_not_handoff(
    tiny_steps: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    asks: List[str] = []

    def fake_ask(
        messages: List[Dict[str, str]],
        **_kwargs: Any,
    ) -> str:
        asks.append(str(messages[-1].get("content") or ""))
        return "{}"

    monkeypatch.setattr(explain_pipe, "ask", fake_ask)
    monkeypatch.setattr(explain_pipe, "load_allowlisted_docs", lambda _name: "")
    monkeypatch.setattr(
        explain_pipe,
        "wiki_system_prompt",
        lambda _catalog, docs_excerpt="": "sys",
    )
    monkeypatch.setattr(explain_pipe, "clear_fs_read_cache", lambda: None)
    monkeypatch.setattr(explain_pipe, "compact_working_messages", lambda m: m)

    out = explain_pipe.run_wiki(
        ToolCatalog(),
        "夏普比率在新茶里怎么算",
        memory=[],
        provider_id="regex",
        session_id="loop1",
        billing={},
    )
    assert out.get("handoff") is False
    reply = str(out.get("reply") or "")
    assert "暂时" in reply or "依据" in reply or "不清楚" in reply
    assert any("步数已用尽" in a or "search_exhausted" in a for a in asks) or len(asks) >= 3


def test_wiki_insufficient_tool_keeps_searching(
    tiny_steps: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen_nudges: List[str] = []
    step = {"n": 0}

    def fake_ask(
        messages: List[Dict[str, str]],
        **_kwargs: Any,
    ) -> str:
        step["n"] += 1
        for msg in messages:
            body = str(msg.get("content") or "")
            if "还没有足够答案" in body or "换一条" in body:
                seen_nudges.append(body)
        if step["n"] == 1:
            return '{"tool":"search_knowledge","arguments":{"query":"夏普","scope":"wiki"}}'
        if step["n"] == 2:
            return '{"reply":"根据工具结果，夏普在报告里是这样读的。"}'
        return '{"reply":"收束"}'

    def fake_use_tool(_catalog: Any, tool: str, _args: Any) -> Dict[str, Any]:
        assert tool == "search_knowledge"
        return {"ok": False, "error": "not found"}

    monkeypatch.setattr(explain_pipe, "ask", fake_ask)
    monkeypatch.setattr(explain_pipe, "use_tool", fake_use_tool)
    monkeypatch.setattr(explain_pipe, "load_allowlisted_docs", lambda _name: "")
    monkeypatch.setattr(
        explain_pipe,
        "wiki_system_prompt",
        lambda _catalog, docs_excerpt="": "sys",
    )
    monkeypatch.setattr(explain_pipe, "clear_fs_read_cache", lambda: None)
    monkeypatch.setattr(explain_pipe, "compact_working_messages", lambda m: m)
    monkeypatch.setattr(explain_pipe, "update_state_from_tool", lambda *_a, **_k: None)
    monkeypatch.setattr(
        explain_pipe, "record_tool_seen", lambda *_a, **_k: None
    )
    monkeypatch.setattr(
        explain_pipe, "clip_tool_result_content", lambda text: text
    )

    out = explain_pipe.run_wiki(
        ToolCatalog(),
        "夏普怎么算",
        memory=[],
        provider_id="regex",
        session_id="loop2",
        billing={},
    )
    assert seen_nudges, "expected keep_searching after insufficient tool"
    assert out.get("handoff") is False
    assert "夏普" in str(out.get("reply") or "")

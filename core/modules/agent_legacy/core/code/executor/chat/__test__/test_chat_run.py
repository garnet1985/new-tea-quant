"""闲聊：可搜网；非打招呼不强调擅长；剥掉文内免责。"""

from __future__ import annotations

import importlib
from typing import Any, Dict, List

import pytest

from core.modules.agent_legacy.core.code.conf.conf import PRODUCT_PROVIDER_ID
from core.modules.agent_legacy.core.code.reply.finalize import PRODUCT_DISCLAIMER

chat_mod = importlib.import_module(
    "core.modules.agent_legacy.core.code.executor.chat.run"
)


class _FakeCatalog:
    def list_tools(self):
        return []


def test_chat_asks_and_strips_disclaimer(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: Dict[str, Any] = {}

    def fake_ask(messages, **kwargs):
        seen["system"] = messages[0]["content"]
        seen["intent"] = kwargs.get("ntq_intent")
        return (
            "巴菲特坚持买生意而不是炒股票。\n\n"
            f"{PRODUCT_DISCLAIMER}"
        )

    monkeypatch.setattr(chat_mod, "ask", fake_ask)
    monkeypatch.setattr(
        chat_mod,
        "usable_reply",
        lambda raw: str(raw or "").strip(),
    )
    monkeypatch.setattr(
        chat_mod,
        "decision",
        lambda raw, names: {"reply": str(raw or "").strip()},
    )
    out = chat_mod.run(
        "巴菲特有什么著名的交易思路？",
        catalog=_FakeCatalog(),
        memory=[],
        provider_id=PRODUCT_PROVIDER_ID,
        billing={},
    )
    assert "巴菲特" in out
    assert PRODUCT_DISCLAIMER not in out
    assert seen["intent"] == "chat"
    assert "不要再自我介绍" in seen["system"] or "直接回答" in seen["system"]


def test_greeting_gets_specialty_nudge(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: List[str] = []

    def fake_ask(messages, **kwargs):
        seen.append(messages[0]["content"])
        return "你好呀，回测解读我拿手；今天想聊点啥？"

    monkeypatch.setattr(chat_mod, "ask", fake_ask)
    monkeypatch.setattr(chat_mod, "usable_reply", lambda raw: str(raw or "").strip())
    monkeypatch.setattr(
        chat_mod,
        "decision",
        lambda raw, names: {"reply": str(raw or "").strip()},
    )
    chat_mod.run(
        "你好新茶",
        catalog=_FakeCatalog(),
        provider_id=PRODUCT_PROVIDER_ID,
        billing={},
    )
    assert any("打招呼" in s for s in seen)


def test_chat_can_call_web_search(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = {"n": 0}

    def fake_ask(messages, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            return '{"tool":"web_search","arguments":{"query":"巴菲特 去世"}}'
        return "公开报道里没有可靠确认，建议看主流媒体。"

    monkeypatch.setattr(chat_mod, "ask", fake_ask)
    monkeypatch.setattr(
        chat_mod,
        "use_tool",
        lambda catalog, tool, args: {"ok": True, "snippet": "no confirmation"},
    )
    out = chat_mod.run(
        "听说他去世了，是真的吗？",
        catalog=_FakeCatalog(),
        provider_id=PRODUCT_PROVIDER_ID,
        billing={},
    )
    assert calls["n"] >= 2
    assert "主流" in out or "确认" in out

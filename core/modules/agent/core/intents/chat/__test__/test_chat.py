"""chat：首次寒暄导回 / 有话题或连续则陪聊。"""

from __future__ import annotations

from core.modules.agent.core.intents.chat.run import run
from core.modules.agent.core.nav.chat import has_clear_chat_topic, route


def test_greeting_guides_ntq():
    assert not has_clear_chat_topic("你好")
    assert route({}, text="你好") == "chat/guide_ntq"
    out = run("你好", session_id="c1")
    assert out.status == "done"
    assert "guide_ntq" in (out.short_patch.get("path") or [])
    assert "新茶" in (out.output or "")


def test_topic_companion():
    assert has_clear_chat_topic("今天天气怎么样")
    assert route({}, text="今天天气怎么样") == "chat/companion"
    out = run(
        "今天天气怎么样",
        session_id="c2",
        extras={"chat_draft": "晴天哦。"},
    )
    assert out.short_patch.get("path") == ["companion"]
    assert out.output == "晴天哦。"
    assert out.short_patch.get("chat_turns") == 1


def test_ongoing_companion():
    assert route({"chat_turns": 1}, text="你好") == "chat/companion"
    out = run(
        "嗯嗯",
        session_id="c3",
        short={"chat_turns": 1, "last_intent": "chat"},
        extras={"chat_draft": "继续聊～"},
    )
    assert out.short_patch.get("path") == ["companion"]
    assert out.short_patch.get("chat_turns") == 2


def test_companion_llm_gets_memory(monkeypatch):
    from core.modules.agent.core.intents.chat.chains import companion as mod

    captured = {}

    def fake_memory(session_id, *, lane="narrow"):
        return (
            [{"role": "system", "content": f"mem:{session_id}:{lane}"}],
            {},
        )

    def fake_ask(messages, **kwargs):
        captured["messages"] = messages
        captured["provider_id"] = kwargs.get("provider_id")
        return "聊天气挺好的。"

    monkeypatch.setattr(
        "core.modules.agent.core.infra.context.turn_messages.memory_messages",
        fake_memory,
    )
    monkeypatch.setattr(
        "core.modules.agent.core.infra.llm.complete.ask",
        fake_ask,
    )
    out = run(
        "今天天气怎么样",
        session_id="c_mem",
        provider_id="ntq",
    )
    assert out.output == "聊天气挺好的。"
    assert captured.get("provider_id") == "ntq"
    roles = [m.get("content") for m in captured.get("messages") or []]
    assert any(str(c).startswith("mem:c_mem:narrow") for c in roles)

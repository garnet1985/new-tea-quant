"""策略 / 标签 key 猜测。"""

from __future__ import annotations

from core.modules.agent.core.intents.work.keys import guess_strategy_key, guess_tag_key


def test_guess_strategy_explicit_and_hint():
    assert guess_strategy_key("key=demo/ma20") == "demo/ma20"
    assert guess_strategy_key("帮我写一个均线策略并回测").endswith("/ma") or (
        guess_strategy_key("帮我写一个均线策略并回测") == "draft/ma"
    )


def test_guess_tag_flat():
    key = guess_tag_key("新建动量标签")
    assert "momentum" in key or key.startswith("draft_tag")

"""指代/纠错：分流须带最近对话；误进 work 时仍 handoff search。"""

from __future__ import annotations

from core.modules.agent.core.nav import patterns as P
from core.modules.agent.core.nav.router import (
    _nav_memory_block,
    _nav_recent_dialogue,
    nav_user_with_memory,
)
from core.modules.agent.core.intents.work.chains.entry import WorkStrategyAuthorChain
from core.modules.agent.core.infra.loop.types import StepContext
from core.modules.agent.core.infra.memory import session_store as store


def test_name_correction_detect():
    assert P.is_name_correction("抱歉，深科技")
    assert P.correction_symbol_hint("抱歉，深科技") == "深科技"
    assert P.is_name_correction("我说错了是平安银行")
    assert not P.is_name_correction("帮我写一个均线策略并回测")


def test_nav_memory_includes_recent_transcript(tmp_path, monkeypatch):
    """根因：分流若不带最近原文，模型看不见「sorry」在纠上一轮查票。"""
    monkeypatch.setattr(store, "sessions_root", lambda: tmp_path / "sessions")
    sid = "nav_recent"
    store.append_turn(
        user="深发展现在股价多少",
        reply="暂未找到可核对的报价，请换个说法或给出代码。",
        channel="ntq",
        handoff=False,
        session_id=sid,
    )
    recent = _nav_recent_dialogue(sid, turns=2, reply_chars=280)
    assert "深发展" in recent
    assert "暂未找到" in recent
    block = _nav_memory_block(sid)
    assert "最近对话" in block
    assert "深发展" in block
    body = nav_user_with_memory("抱歉，深科技", sid)
    assert "深发展" in body
    assert "用户本轮" in body
    assert "抱歉，深科技" in body


def test_strategy_author_handoff_on_correction():
    """兜底：即便误进 work，也不要把纠错句写成测试计划。"""
    out = WorkStrategyAuthorChain().run(
        StepContext(user_text="抱歉，深科技", session_id="nc1")
    )
    assert out.status == "handoff"
    assert out.handoff_intent == "search"
    assert "测试计划" not in (out.output or "")

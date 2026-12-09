"""advice：短邀请验证/扫描，不复读、不假确认。"""

from __future__ import annotations

from core.modules.agent_legacy.core.code.executor.advice.run import run


def test_advice_invites_next_without_echo_or_confirm() -> None:
    idea = (
        "我有个想法，如果一个股票当前价格是三年前低点，"
        "财务也不更差，就可以假设触底反弹。你有办法验证吗？"
    )
    reply = run(idea)
    assert idea not in reply
    assert "确认这句" not in reply
    assert "准则" in reply
    assert "历史上验证" in reply or "验证" in reply
    assert "扫描" in reply
    assert "[下一步]" in reply

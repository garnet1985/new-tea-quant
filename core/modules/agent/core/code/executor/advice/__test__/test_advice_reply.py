"""advice：引用原句，邀请收成可验证/可扫描的准则。"""

from __future__ import annotations

from core.modules.agent.core.code.executor.advice.run import run


def test_advice_quotes_the_idea() -> None:
    reply = run("油价上去相关板块会跟着动")
    assert "油价上去相关板块会跟着动" in reply
    assert "准则" in reply and "扫描" in reply

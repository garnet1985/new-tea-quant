"""品牌身份：固定 intro，不调模型。"""

from __future__ import annotations

from core.modules.agent_legacy.core.code.executor.identity.run import run
from core.modules.agent_legacy.core.code.nav.patterns import is_product_identity_question


def test_identity_intro_has_brand_and_pillars():
    reply = run("你是谁")
    assert "新茶" in reply
    assert "New Tea Quant" in reply
    assert "历史验证" in reply
    assert "市场扫描" in reply
    assert "[下一步]" in reply


def test_identity_question_detector():
    assert is_product_identity_question("NTQ 是什么")
    assert is_product_identity_question("新茶是谁")
    assert not is_product_identity_question("帮我回测 ma_cross")

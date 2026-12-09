"""占位策略名正则：拦 A/B/C，不误伤「策略 settings」。"""

from __future__ import annotations

from core.modules.agent_legacy.core.code.nav.patterns import FABRICATED_STRATEGY_RE


def test_fabricated_placeholders_hit():
    assert FABRICATED_STRATEGY_RE.search("策略 A 收益最好")
    assert FABRICATED_STRATEGY_RE.search("Strategy B 也不错")
    assert FABRICATED_STRATEGY_RE.search("策略甲领先")


def test_fee_and_settings_prose_not_fabricated():
    assert not FABRICATED_STRATEGY_RE.search("手续费不在策略 settings.fees")
    assert not FABRICATED_STRATEGY_RE.search("写在策略 settings 里会被忽略")
    assert not FABRICATED_STRATEGY_RE.search("策略 API 见 USER_GUIDE")
    assert not FABRICATED_STRATEGY_RE.search("策略名必须真实")

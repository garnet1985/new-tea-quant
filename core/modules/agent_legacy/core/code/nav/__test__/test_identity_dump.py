"""身份/能力清单照抄检测；建成对照应判 force_work。"""

from __future__ import annotations

from core.modules.agent_legacy.core.code.nav import patterns as P


def test_force_work_built_compare() -> None:
    assert P.force_work("顺便把 10/60 和 20/120 也建成对照，一起比较")


def test_looks_like_identity_dump() -> None:
    dump = (
        "抱歉刚才建了空目录。我是新茶，桌面上的助理。\n"
        "我能帮您做这些：\n"
        "1. 解答怎么用\n"
        "2. 写/改策略\n"
        "3. 启动回测与报告解读\n"
        "4. 查本机状态与背景知识\n"
    )
    assert P.looks_like_identity_dump(dump)
    assert P.looks_like_identity_dump(
        "新茶（助理）在本机帮你做这些事：\n- 解答 NTQ 用法"
    )
    assert not P.looks_like_identity_dump(
        "已把 10/60、20/120 写成对照参数，接下来要不要跑价格回测？"
    )

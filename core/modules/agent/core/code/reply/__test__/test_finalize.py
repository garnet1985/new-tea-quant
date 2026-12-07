"""回复收尾：多问拼段、免责与下一步归一。"""

from __future__ import annotations

from core.modules.agent.core.code.reply.finalize import (
    PRODUCT_DISCLAIMER,
    merge_queue_replies,
)


def test_merge_queue_replies_keeps_one_disclaimer_and_two_next() -> None:
    merged = merge_queue_replies(
        [
            (
                "模块是做什么的？",
                f"> 结论：规矩本。\n\n{PRODUCT_DISCLAIMER}\n\n[下一步]\n- 看费率组成\n- 看怎么挂载",
            ),
            (
                "有哪些API？",
                f"> 结论：主要是 MarketRules。\n\n{PRODUCT_DISCLAIMER}\n\n[下一步]\n- 读 USER_GUIDE\n- 列本机市场",
            ),
            (
                "费率能按时段变吗？",
                f"> 结论：目前不能。\n\n{PRODUCT_DISCLAIMER}\n\n[下一步]\n- 看费用项怎么配\n- 自定义市场怎么写",
            ),
        ]
    )
    assert merged.count(PRODUCT_DISCLAIMER) == 1
    assert merged.count("[下一步]") == 1
    assert "## 模块是做什么的？" in merged
    assert "## 有哪些API？" in merged
    assert "## 费率能按时段变吗？" in merged
    next_block = merged.split("[下一步]", 1)[1]
    bullets = [ln for ln in next_block.splitlines() if ln.strip().startswith("-")]
    assert len(bullets) == 2
    assert "看费用项怎么配" in bullets[0]
    assert "自定义市场怎么写" in bullets[1]


def test_single_part_passthrough() -> None:
    raw = f"单段回答\n\n{PRODUCT_DISCLAIMER}\n\n[下一步]\n- 继续问"
    assert merge_queue_replies([("任意", raw)]) == raw

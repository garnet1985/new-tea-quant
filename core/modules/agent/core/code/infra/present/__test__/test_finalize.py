"""回复收尾：多问拼段、免责与下一步归一。"""

from __future__ import annotations

from core.modules.agent.core.code.infra.present.finalize import (
    PRODUCT_DISCLAIMER,
    ensure_product_disclaimer,
    merge_queue_replies,
    present_outcome,
    scenario_wants_disclaimer,
    strip_product_disclaimer,
)


def test_scenario_wants_disclaimer_only_backtest_or_report_tools() -> None:
    assert scenario_wants_disclaimer("backtest_scan")
    assert scenario_wants_disclaimer("backtest_price")
    assert not scenario_wants_disclaimer(None)
    assert not scenario_wants_disclaimer("other")
    assert scenario_wants_disclaimer(
        None,
        [{"tool": "read_report", "ok": True, "kind": "scan"}],
    )
    assert not scenario_wants_disclaimer(
        None,
        [{"tool": "read_file", "ok": True}],
    )


def test_strip_and_ensure_disclaimer() -> None:
    raw = f"结论：赚了。\n\n{PRODUCT_DISCLAIMER}"
    assert PRODUCT_DISCLAIMER not in strip_product_disclaimer(raw)
    ensured = ensure_product_disclaimer("结论：赚了。")
    assert ensured.endswith(PRODUCT_DISCLAIMER)
    assert ensure_product_disclaimer(raw).count(PRODUCT_DISCLAIMER) == 1


def test_present_outcome_strips_disclaimer_without_report(
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        "core.modules.agent.core.code.infra.present.finalize.resolve_present_scenario",
        lambda *_a, **_k: None,
    )
    monkeypatch.setattr(
        "core.modules.agent.core.code.infra.present.finalize.run_present",
        lambda **kwargs: f"本机版本 0.6.2\n\n{PRODUCT_DISCLAIMER}",
    )
    out = present_outcome(
        "帮我查一下本机 NTQ 现在是什么版本",
        "本机版本 0.6.2",
        provider_id="ntq",
    )
    assert "0.6.2" in out
    assert PRODUCT_DISCLAIMER not in out


def test_present_outcome_skips_template_for_stall(monkeypatch) -> None:
    """空转停住不要套回测模版编成「报告未完成」。"""
    called = {"present": 0}

    def boom(**_kwargs):
        called["present"] += 1
        return "假报告卡片"

    monkeypatch.setattr(
        "core.modules.agent.core.code.infra.present.finalize.resolve_present_scenario",
        lambda *_a, **_k: "backtest_price",
    )
    monkeypatch.setattr(
        "core.modules.agent.core.code.infra.present.finalize.run_present",
        boom,
    )
    stall = (
        "这一段我反复空转（无效回复、重复探路或修错未推进），"
        "已先停住以免空耗额度。请给更具体的下一步。"
    )
    out = present_outcome(
        "选这个：20% 分位以下",
        {
            "reply": stall,
            "tools_seen": [{"tool": "start_strategy_job", "ok": True}],
        },
        provider_id="ntq",
    )
    assert called["present"] == 0
    assert "假报告" not in out
    assert "反复空转" in out
    assert PRODUCT_DISCLAIMER not in out


def test_present_outcome_keeps_disclaimer_for_scan(
    monkeypatch,
) -> None:
    monkeypatch.setattr(
        "core.modules.agent.core.code.infra.present.finalize.resolve_present_scenario",
        lambda *_a, **_k: "backtest_scan",
    )
    monkeypatch.setattr(
        "core.modules.agent.core.code.infra.present.finalize.run_present",
        lambda **kwargs: "扫到 3 个机会",
    )
    out = present_outcome(
        "解读一下扫描",
        {
            "reply": "扫到 3 个机会",
            "tools_seen": [{"tool": "read_report", "ok": True, "kind": "scan"}],
        },
        provider_id="ntq",
    )
    assert out.endswith(PRODUCT_DISCLAIMER)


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

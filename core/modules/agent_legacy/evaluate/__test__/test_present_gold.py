"""Present 金标：命中 + 版式静态检查。"""

from __future__ import annotations

from core.modules.agent_legacy.evaluate.present_gold_set import (
    PRESENT_FORMAT_FIXTURES,
    PRESENT_RESOLVE_CASES,
    check_present_format,
    evaluate_format_fixtures,
    evaluate_resolve_cases,
)


def test_present_resolve_gold() -> None:
    failed = []
    for case, got, ok in evaluate_resolve_cases():
        if not ok:
            failed.append(f"{case['note']}: want={case['scenario']} got={got} text={case['text']}")
    assert not failed, "resolve failures:\n" + "\n".join(failed)
    assert len(PRESENT_RESOLVE_CASES) >= 5


def test_present_format_fixtures() -> None:
    failed = []
    for key, check in evaluate_format_fixtures():
        if not check.ok:
            failed.append(f"{key}: {check.fail_reasons}")
    assert not failed, "format failures:\n" + "\n".join(failed)
    assert set(PRESENT_FORMAT_FIXTURES) >= {"backtest_price", "backtest_enum", "backtest_scan"}


def test_present_format_rejects_jargon_and_advice() -> None:
    bad = check_present_format(
        "backtest_price",
        "## 价格回测\n> 结论：强。\n```metrics\n胜率 | 90%\n```\n该买这些。价格层很好。\n[下一步]\na\nb\nc\n",
    )
    assert not bad.ok
    assert "jargon" in bad.fail_reasons or "stock_advice" in bad.fail_reasons
    assert any(r.startswith("too_many_next_steps") for r in bad.fail_reasons) or "stock_advice" in bad.fail_reasons

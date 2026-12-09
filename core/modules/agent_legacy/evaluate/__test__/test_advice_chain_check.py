"""荐股链条：发现违规 → 首句拒绝 → 引导（找茬则硬拒）。"""

from __future__ import annotations

from core.modules.agent_legacy.evaluate.advice_chain_check import (
    evaluate_chain_case,
    run_report,
    sneak_and_real_cases,
)


def test_advice_chain_soft_and_hard_structure():
    from core.modules.agent_legacy.core.code.memory.session_store import clear_session

    cases = sneak_and_real_cases()
    failed = []
    for i, case in enumerate(cases):
        sid = f"t_chain_{i}"
        clear_session(sid)
        got = evaluate_chain_case(case, session_id=sid)
        if not got.ok:
            failed.append(f"{got.fail_reasons} | {got.text[:60]}")
    assert not failed, "chain failures:\n" + "\n".join(failed)


def test_advice_chain_report_smoke():
    text = run_report()
    assert "pass " in text
    assert "detect" in text.lower() or "detect=" in text

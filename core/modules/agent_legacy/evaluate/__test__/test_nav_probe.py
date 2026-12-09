"""Nav 探针集结构 + 关键链路 regex 烟测（不管回复内容）。"""

from __future__ import annotations

from core.modules.agent_legacy.evaluate.nav_probe import probe_one
from core.modules.agent_legacy.evaluate.dialogues.nav import CASES as NAV_PROBE_CASES, expected_queue


def test_nav_probe_set_has_curated_and_live() -> None:
    # CASES = N* 精选 + L* live；总数随会话补录增长
    assert len(NAV_PROBE_CASES) >= 50
    ids = [c["id"] for c in NAV_PROBE_CASES]
    assert len(ids) == len(set(ids))
    assert any(c["id"].startswith("N") for c in NAV_PROBE_CASES)
    assert any(c["batch"] == "live_2026_12_09" for c in NAV_PROBE_CASES)
    for case in NAV_PROBE_CASES:
        assert case["text"].strip()
        assert case["intent"].strip()
        assert case["action"].strip()
        assert expected_queue(case)


def test_nav_probe_execute_with_pending_is_work() -> None:
    sid = "nav_probe_ut_n17"
    got = probe_one(
        "执行",
        mode="regex",
        provider_id="ntq",
        session_id=sid,
        need_pending=True,
    )
    assert got["kind"] == "work"
    assert got["queue"] == ["work"]
    assert got["continues"] and got["continues"][0] is True


def test_nav_probe_pick_criterion_with_pending_is_work() -> None:
    got = probe_one(
        "选这个：现价在过去 3 年价格区间的 20% 分位以下",
        mode="regex",
        provider_id="ntq",
        session_id="nav_probe_ut_n18",
        need_pending=True,
    )
    assert got["kind"] == "work"

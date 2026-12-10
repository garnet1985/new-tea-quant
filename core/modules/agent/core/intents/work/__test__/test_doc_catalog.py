"""how-to 短目录：启发式选卡 + 正文可加载。"""

from __future__ import annotations

from pathlib import Path

from core.modules.agent.core.intents.work.doc_catalog import (
    HOWTO_CARDS,
    load_card_body,
    pick_howto_heuristic,
)


def test_catalog_covers_expected_ids() -> None:
    ids = {c.doc_id for c in HOWTO_CARDS}
    assert {
        "hooks",
        "indicators",
        "write",
        "settings",
        "run",
        "report",
        "tpl_settings",
        "tpl_strategy",
        "ex_settings",
    }.issubset(ids)


def test_heuristic_maps_common_errors() -> None:
    assert pick_howto_heuristic("Records 没有 len(); 禁止 len(records)") == "hooks"
    assert pick_howto_heuristic("settings 缺少 simulation（须为 dict）") == "settings"
    assert pick_howto_heuristic("start_strategy_job 失败 ignore_cache") == "run"
    assert pick_howto_heuristic("夏普怎么算") == "sharpe"
    # 已读 settings 后换下一张
    assert (
        pick_howto_heuristic(
            "settings 缺少 simulation",
            tried_ids=["settings"],
        )
        == "tpl_settings"
    )


def test_pick_howto_skips_llm_when_strong_match(monkeypatch) -> None:
    from core.modules.agent.core.intents.work import doc_catalog as dc

    called = {"n": 0}

    def boom(*_a, **_k):
        called["n"] += 1
        raise AssertionError("LLM should not run on strong match")

    monkeypatch.setattr(dc, "_pick_howto_llm", boom)
    assert (
        dc.pick_howto_doc(
            "settings 缺少 simulation（须为 dict）",
            provider_id="ntq",
        )
        == "settings"
    )
    assert called["n"] == 0


def test_module_cards_load() -> None:
    for card in HOWTO_CARDS:
        if card.root != "module_doc":
            continue
        body = load_card_body(card)
        assert body, f"empty body for {card.doc_id}"
        path = Path(__file__).resolve().parents[5] / "strategy" / card.path
        # parents: __test__ work intents core agent modules → wait
        # file at agent/core/intents/work/__test__/test_doc_catalog.py
        # parents[0]=__test__ [1]=work [2]=intents [3]=core [4]=agent [5]=modules
        assert path.is_file(), path

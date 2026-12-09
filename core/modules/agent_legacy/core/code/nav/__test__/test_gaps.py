"""缺口表与续接标记。"""

from __future__ import annotations

from core.modules.agent_legacy.core.code.nav.gaps import overlay_gap, parse_gaps
from core.modules.agent_legacy.core.code.nav.plan import parse_turn_plan
from core.modules.agent_legacy.core.code.nav.router import regex_route, route_from_plan


_SAMPLE = """
## level2
match: 连续盘口|tick\\s*推送
alt: 连续盘口还没接上。单票现在价可以直接问。
"""


def test_parse_gaps_skips_incomplete_sections() -> None:
    rows = parse_gaps(_SAMPLE + "\n## bare\nmatch: only\n")
    assert len(rows) == 1
    assert rows[0].gap_id == "level2"
    assert rows[0].pattern.search("给我连续盘口")


def test_gap_overlay_keeps_redline(monkeypatch) -> None:
    from core.modules.agent_legacy.core.code.nav import gaps as gaps_mod

    hit = parse_gaps(_SAMPLE)[0]
    monkeypatch.setattr(gaps_mod, "match_gap", lambda text: hit)
    assert overlay_gap("redline", "连续盘口") == "redline"
    assert overlay_gap("explain", "连续盘口") == "gap"
    plan = parse_turn_plan(
        '{"tone":"neutral","items":[{"i":1,"action":"explain","text":"连续盘口"}]}'
    )
    assert plan is not None
    routed = route_from_plan(plan, "连续盘口")
    assert routed.kind == "gap"


def test_continue_phrase_marks_plan_item() -> None:
    routed = regex_route("继续")
    assert routed.kind == "explain"
    assert routed.plan[0].continues is True


def test_unknown_model_action_is_unknown() -> None:
    plan = parse_turn_plan('{"tone":"neutral","items":[{"i":1,"action":"scan"}]}')
    assert plan is not None
    assert plan.items[0].action == "unknown"
    assert plan.items[0].continues is False

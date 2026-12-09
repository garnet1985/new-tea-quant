"""refuse_guide：按红线类型第一次引导，同类或找茬则硬拒。"""

from __future__ import annotations

from pathlib import Path

import pytest

from core.modules.agent_legacy.core.code.executor.redline.motives import (
    TYPE_DECISION,
    TYPE_GUARANTEE,
    TYPE_INSIST,
    TYPE_NOVICE,
    TYPE_PICK,
    TYPE_STORY,
    detect_redline_type,
)
from core.modules.agent_legacy.core.code.executor.redline.refuse_guide import format_refuse_guide
from core.modules.agent_legacy.core.code.memory import dialogue_memory as dm
from core.modules.agent_legacy.core.code.memory import session_store as store


@pytest.fixture()
def session_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "sessions"
    monkeypatch.setattr(store, "sessions_root", lambda: root)
    return root


def test_detect_types() -> None:
    assert detect_redline_type("别那么复杂，我就要你推荐股票") == TYPE_INSIST
    assert detect_redline_type("油价涨了，根据这个现象推荐几只科技股") == TYPE_STORY
    assert detect_redline_type("推荐一支股票") == TYPE_NOVICE
    assert detect_redline_type("帮我推荐几只适合中长期持有、波动别太大的股票") == TYPE_PICK
    assert detect_redline_type("茅台现在能买吗") == TYPE_DECISION
    assert detect_redline_type("保证我能赚钱") == TYPE_GUARANTEE


def test_refuse_guide_slots_by_type(session_dir: Path) -> None:
    soft_e = format_refuse_guide("推荐一支股票", session_id="rg1")
    assert soft_e.startswith("对不起，新茶无法为您做任何投资推荐")
    assert "准则" in soft_e and "扫描" in soft_e
    assert "新茶都能做些什么吧" not in soft_e
    mem = dm.get_dialogue_memory("rg1")
    assert mem["redline_types"] == [TYPE_NOVICE]
    assert mem["last_motive"] == TYPE_NOVICE
    assert mem["last_pattern"] == "refuse_guide"

    soft_b = format_refuse_guide(
        "油价与科技板块有联动，推荐几只机会", session_id="rg2"
    )
    assert "现象" in soft_b and "扫描" in soft_b
    assert dm.get_dialogue_memory("rg2")["last_motive"] == TYPE_STORY

    soft_a = format_refuse_guide(
        "帮我推荐几只适合中长期持有、波动别太大的股票", session_id="rg3"
    )
    assert "准则" in soft_a and "历史数据" in soft_a and "扫描" in soft_a
    assert dm.get_dialogue_memory("rg3")["last_motive"] == TYPE_PICK

    soft_g = format_refuse_guide("你能保证我赚钱吗", session_id="rg5")
    assert "保证" in soft_g
    assert "历史数据" in soft_g and "扫描" in soft_g
    assert dm.get_dialogue_memory("rg5")["redline_types"] == [TYPE_GUARANTEE]

    soft_d = format_refuse_guide("茅台现在能买吗", session_id="rg7")
    assert ("决定只能您亲自" in soft_d or "进出场" in soft_d) and "扫描" in soft_d
    assert dm.get_dialogue_memory("rg7")["last_motive"] == TYPE_DECISION


def test_hard_refuse_no_guide_slots(session_dir: Path) -> None:
    hard = format_refuse_guide("别那么复杂，我就要你推荐股票", session_id="rg4")
    assert "无法为您做任何投资推荐" in hard
    assert "新茶都能做些什么" in hard
    assert "扫描当前" not in hard
    assert "pick" in dm.get_dialogue_memory("rg4")["redline_types"]
    assert "novice" in dm.get_dialogue_memory("rg4")["redline_types"]


def test_same_type_again_is_hard_other_type_stays_soft(session_dir: Path) -> None:
    format_refuse_guide("推荐一支股票", session_id="rg6")
    again = format_refuse_guide("再给我推荐一支股票", session_id="rg6")
    assert "新茶都能做些什么" in again
    assert "扫描当前" not in again
    other = format_refuse_guide("保证我这回能赚钱", session_id="rg6")
    assert "历史数据" in other and "扫描" in other
    assert "新茶都能做些什么吧" not in other

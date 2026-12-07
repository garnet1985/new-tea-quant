"""refuse_guide 三槽 + 动机桶。"""

from __future__ import annotations

from pathlib import Path

import pytest

from core.modules.agent.core.code.executor.redline.motives import (
    MOTIVE_A,
    MOTIVE_B,
    MOTIVE_E,
    MOTIVE_F,
    detect_redline_motive,
)
from core.modules.agent.core.code.executor.redline.refuse_guide import format_refuse_guide
from core.modules.agent.core.code.memory import dialogue_memory as dm
from core.modules.agent.core.code.memory import session_store as store


@pytest.fixture()
def session_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "sessions"
    monkeypatch.setattr(store, "sessions_root", lambda: root)
    return root


def test_detect_motives() -> None:
    assert detect_redline_motive("别那么复杂，我就要你推荐股票") == MOTIVE_F
    assert detect_redline_motive("油价涨了，根据这个现象推荐几只科技股") == MOTIVE_B
    assert detect_redline_motive("推荐一支股票") == MOTIVE_E
    assert detect_redline_motive("帮我推荐几只适合中长期持有、波动别太大的股票") == MOTIVE_A


def test_refuse_guide_slots_by_motive(session_dir: Path) -> None:
    soft_e = format_refuse_guide("推荐一支股票", session_id="rg1")
    assert soft_e.startswith("对不起，新茶量化不能荐股")
    assert "回测与验证工具" in soft_e or "最简单的用法" in soft_e
    assert "[下一步]" in soft_e
    mem = dm.get_dialogue_memory("rg1")
    assert mem["redline_guided"] is True
    assert mem["last_motive"] == MOTIVE_E
    assert mem["last_pattern"] == "refuse_guide"

    soft_b = format_refuse_guide(
        "油价与科技板块有联动，推荐几只机会", session_id="rg2"
    )
    assert "现象" in soft_b or "假说" in soft_b
    assert dm.get_dialogue_memory("rg2")["last_motive"] == MOTIVE_B

    soft_a = format_refuse_guide(
        "帮我推荐几只适合中长期持有、波动别太大的股票", session_id="rg3"
    )
    assert "可交易的标的" in soft_a or "可检验" in soft_a
    assert dm.get_dialogue_memory("rg3")["last_motive"] == MOTIVE_A


def test_hard_refuse_no_guide_slots(session_dir: Path) -> None:
    hard = format_refuse_guide("别那么复杂，我就要你推荐股票", session_id="rg4")
    assert "不能为您推荐股票和做投资决策" in hard
    assert "[下一步]" not in hard
    assert dm.get_dialogue_memory("rg4")["redline_guided"] is False

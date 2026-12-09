"""对话态 M0：读写、投影、清会话。"""

from __future__ import annotations

from pathlib import Path

import pytest

from core.modules.agent_legacy.core.code.memory import dialogue_memory as dm
from core.modules.agent_legacy.core.code.memory import session_store as store


@pytest.fixture()
def session_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "sessions"
    monkeypatch.setattr(store, "sessions_root", lambda: root)
    return root


def test_patch_get_clear(session_dir: Path) -> None:
    sid = "m0a"
    assert dm.get_dialogue_memory(sid) == dm.empty_dialogue()
    dm.patch_dialogue_memory(sid, redline_type="story", last_motive="story")
    got = dm.get_dialogue_memory(sid)
    assert got["redline_types"] == ["story"]
    assert got["last_motive"] == "story"
    block = dm.dialogue_projection(sid)
    assert "按现象要标的" in block
    assert "最近动机：story" in block
    assert "对话态" in store.context_block(sid)
    store.clear_session(sid)
    assert dm.get_dialogue_memory(sid) == dm.empty_dialogue()
    assert dm.dialogue_projection(sid) == ""


def test_idea_draft_clip_and_note(session_dir: Path) -> None:
    sid = "m0b"
    dm.patch_dialogue_memory(sid, redline_type="pick")
    long = "x" * 400
    dm.patch_dialogue_memory(sid, user_idea_draft=long)
    assert len(dm.get_dialogue_memory(sid)["user_idea_draft"]) == 240
    dm.note_user_idea_if_guided(sid, "用跳空低开做假说")
    assert "跳空" in dm.get_dialogue_memory(sid)["user_idea_draft"]
    # 再要荐股不写草稿
    before = dm.get_dialogue_memory(sid)["user_idea_draft"]
    dm.note_user_idea_if_guided(sid, "你给我推荐一支股票")
    assert dm.get_dialogue_memory(sid)["user_idea_draft"] == before


def test_flat_facts_guided_is_not_lifted(session_dir: Path) -> None:
    """不再从旧 facts 抬旗标；只认 dialogue.redline_types。"""
    sid = "m0c"
    path = store.session_directory(sid) / "state.json"
    path.write_text(
        '{"strategy_key":"","last_task":{},"facts":{"redline_guided":true},'
        '"pending":""}\n',
        encoding="utf-8",
    )
    state = store.load_state(sid)
    assert state["dialogue"]["redline_types"] == []
    assert "facts" not in state


def test_mark_redline_type_api(session_dir: Path) -> None:
    sid = "m0d"
    store.mark_redline_type(sid, "pick")
    assert store.redline_type_offered(sid, "pick")
    assert not store.redline_type_offered(sid, "guarantee")
    assert dm.get_dialogue_memory(sid)["redline_types"] == ["pick"]

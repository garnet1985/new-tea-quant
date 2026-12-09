"""M1：Task 开闭、Recent 卡、投影、旧 flat 迁移。"""

from __future__ import annotations

from pathlib import Path

import pytest

from core.modules.agent_legacy.core.code.memory import session_store as store
from core.modules.agent_legacy.core.code.memory import task_memory as tm


@pytest.fixture()
def session_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "sessions"
    monkeypatch.setattr(store, "sessions_root", lambda: root)
    return root


def test_open_close_recent_and_projection(session_dir: Path) -> None:
    sid = "t1"
    task = tm.ensure_worker_task(sid, goal="回测 ma20")
    assert task["status"] == "active"
    assert "ma20" in task["goal"]
    store.set_pending(store.PENDING_PLAN_CONFIRM, sid)
    cur = tm.get_task(sid)
    assert cur is not None
    assert cur["pending"] == store.PENDING_PLAN_CONFIRM
    assert cur["status"] == "blocked_confirm"
    assert "待确认" in tm.task_projection(sid)

    store.clear_pending(sid)
    tm.sync_after_worker_reply(sid, reply="回测完成，收益 12%")
    assert tm.get_task(sid) is None
    cards = tm.get_recent_cards(sid)
    assert len(cards) == 1
    assert "回测完成" in cards[0]["one_liner"]
    assert "最近任务卡" in tm.recent_projection(sid)


def test_switch_topic_closes_old(session_dir: Path) -> None:
    sid = "t2"
    tm.ensure_worker_task(sid, goal="任务甲")
    tm.ensure_worker_task(sid, goal="任务乙")
    cur = tm.get_task(sid)
    assert cur is not None
    assert cur["goal"] == "任务乙"
    cards = tm.get_recent_cards(sid)
    assert len(cards) == 1
    assert cards[0]["goal"] == "任务甲"


def test_continues_keeps_current_task(session_dir: Path) -> None:
    sid = "tcont"
    first = tm.ensure_worker_task(sid, goal="任务甲")
    again = tm.ensure_worker_task(sid, goal="那回测呢", continues=True)
    assert again["id"] == first["id"]
    assert again["goal"] == "任务甲"


def test_update_state_from_tool_writes_binding(session_dir: Path) -> None:
    sid = "t3"
    tm.ensure_worker_task(sid, goal="写策略")
    store.update_state_from_tool(
        {"ok": True, "key": "demo_s", "total_return": 0.12},
        sid,
        tool_name="create_strategy",
    )
    cur = tm.get_task(sid)
    assert cur is not None
    assert cur["binding"]["strategy_key"] == "demo_s"
    assert cur["facts"]["total_return"] == 0.12
    block = store.context_block(sid)
    assert "demo_s" in block


def test_migrate_flat_state(session_dir: Path) -> None:
    sid = "t4"
    path = store.session_directory(sid) / "state.json"
    path.write_text(
        '{"strategy_key":"old_s","last_task":{"task_id":"abc","kind":"worker",'
        '"status":"active"},"facts":{"win_rate":0.5,"redline_guided":true},'
        '"pending":"awaiting_plan_confirm"}\n',
        encoding="utf-8",
    )
    state = store.load_state(sid)
    assert state["dialogue"]["redline_types"] == []
    assert state["task"] is not None
    assert state["task"]["binding"]["strategy_key"] == "old_s"
    assert state["task"]["facts"]["win_rate"] == 0.5
    assert "redline_guided" not in state["task"]["facts"]
    assert state["task"]["pending"] == "awaiting_plan_confirm"
    store.save_state(state, sid)
    again = store.load_state(sid)
    assert again["task"]["binding"]["strategy_key"] == "old_s"
    assert "strategy_key" not in (again.keys() - {"task", "recent", "dialogue"})


def test_clear_session_keeps_preferences(
    session_dir: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(store, "agent_root", lambda: tmp_path / "agent")
    store.remember_preference("回答尽量短")
    sid = "t5"
    tm.ensure_worker_task(sid, goal="x")
    store.clear_session(sid)
    assert tm.get_task(sid) is None
    assert tm.get_recent_cards(sid) == []
    assert "回答尽量短" in store.load_preferences()


def test_clear_task_memory_keeps_dialogue_and_optional_recent(
    session_dir: Path,
) -> None:
    sid = "t6"
    tm.ensure_worker_task(sid, goal="甲")
    tm.close_task(sid, one_liner="甲完成")
    tm.ensure_worker_task(sid, goal="乙")
    store.mark_redline_type(sid, "pick")
    store.clear_task_memory(sid, clear_recent=False)
    assert tm.get_task(sid) is None
    assert len(tm.get_recent_cards(sid)) == 1
    assert store.redline_type_offered(sid, "pick")
    store.clear_task_memory(sid, clear_recent=True)
    assert tm.get_recent_cards(sid) == []
    assert store.redline_type_offered(sid, "pick")

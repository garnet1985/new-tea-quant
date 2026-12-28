"""M1：Task 开闭、Recent 卡、投影、旧 flat 迁移。"""

from __future__ import annotations

from pathlib import Path

import pytest

from core.modules.agent.core.infra.memory import session_store as store
from core.modules.agent.core.infra.memory import task_memory as tm


@pytest.fixture()
def session_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "sessions"
    monkeypatch.setattr(store, "sessions_root", lambda: root)
    return root


def test_fourth_live_pending_folds_the_oldest(session_dir: Path) -> None:
    sid = "shelf"
    for goal, key in (
        ("任务甲", "k_a"),
        ("任务乙", "k_b"),
        ("任务丙", "k_c"),
        ("任务丁", "k_d"),
    ):
        tm.open_task(sid, kind="worker", goal=goal)
        tm.patch_task(
            sid,
            binding_updates={"strategy_key": key},
            stage="written",
            working_digest="写到入场",
        )
    focus = tm.get_task(sid)
    assert focus is not None
    assert focus["goal"] == "任务丁"
    assert [item["goal"] for item in tm.get_shelf(sid)] == ["任务丙", "任务乙"]
    cards = tm.get_recent_cards(sid)
    assert len(cards) == 1
    assert cards[0]["goal"] == "任务甲"
    assert cards[0]["binding"]["strategy_key"] == "k_a"
    assert "写到入场" in cards[0]["one_liner"]
    assert "k_a" in cards[0]["one_liner"]
    view = tm.pending_frame_view(sid)
    assert view["top"]["goal"] == "任务丁"
    assert len(view["shelf"]) == 2


def test_recent_drops_the_oldest_past_five(session_dir: Path) -> None:
    sid = "recent6"
    for index in range(6):
        tm.open_task(sid, kind="worker", goal=f"任务{index}")
        tm.close_task(sid, one_liner=f"完成{index}")
    cards = tm.get_recent_cards(sid)
    assert len(cards) == 5
    assert cards[0]["goal"] == "任务1"
    assert cards[-1]["goal"] == "任务5"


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


def test_switch_topic_parks_old(session_dir: Path) -> None:
    sid = "t2"
    tm.ensure_worker_task(sid, goal="任务甲")
    tm.ensure_worker_task(sid, goal="任务乙")
    cur = tm.get_task(sid)
    assert cur is not None
    assert cur["goal"] == "任务乙"
    shelf = tm.get_shelf(sid)
    assert [item["goal"] for item in shelf] == ["任务甲"]
    assert tm.get_recent_cards(sid) == []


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
        tool_name="strategy_ops",
    )
    cur = tm.get_task(sid)
    assert cur is not None
    assert cur["binding"]["strategy_key"] == "demo_s"
    assert cur["facts"]["total_return"] == 0.12
    block = store.context_block(sid)
    assert "demo_s" in block


def test_stage_advances_with_tool_results(session_dir: Path) -> None:
    """策略管线 stage：由工具结果推进，跨 load_state 持久。"""
    sid = "tstage"
    tm.ensure_worker_task(sid, goal="写策略")

    def feed(result: dict, tool: str) -> dict:
        return store.update_state_from_tool(result, sid, tool_name=tool)

    cur = feed({"ok": True, "key": "k1", "action": "create"}, "strategy_ops")
    assert cur["task"]["stage"] == "created"
    cur = feed({"ok": True, "key": "k1", "action": "write"}, "strategy_ops")
    assert cur["task"]["stage"] == "written"
    cur = feed({"ok": True, "key": "k1", "action": "validate"}, "strategy_ops")
    assert cur["task"]["stage"] == "validated"
    # 无关工具 / 失败结果不推进也不倒退
    cur = feed({"ok": True, "count": 1}, "list_dir")
    assert cur["task"]["stage"] == "validated"
    cur = feed({"ok": False, "action": "write"}, "strategy_ops")
    assert cur["task"]["stage"] == "validated"
    cur = feed({"ok": True, "status": "running"}, "start_strategy_job")
    assert cur["task"]["stage"] == "running"
    cur = feed({"ok": True, "status": "completed"}, "read_report")
    assert cur["task"]["stage"] == "reported"
    # 仍在跑的 read_report 不推进
    cur = feed({"ok": True, "status": "running"}, "read_report")
    assert cur["task"]["stage"] == "reported"
    # patch 重写 → 旧 validate/结果作废，倒退回 written
    cur = feed({"ok": True, "key": "k1", "action": "patch"}, "strategy_ops")
    assert cur["task"]["stage"] == "written"
    # 落盘持久
    assert store.load_state(sid)["task"]["stage"] == "written"


def test_patch_stage_monotonic_unless_write(session_dir: Path) -> None:
    sid = "tstage2"
    tm.ensure_worker_task(sid, goal="写策略")
    tm.patch_task(sid, stage="validated")
    # 低位 stage 不许倒退
    tm.patch_task(sid, stage="created")
    assert tm.get_task(sid)["stage"] == "validated"
    # write 例外：允许倒退
    tm.patch_task(sid, stage="written")
    assert tm.get_task(sid)["stage"] == "written"
    # 非法 stage 忽略
    tm.patch_task(sid, stage="bogus")
    assert tm.get_task(sid)["stage"] == "written"
    # 投影带进度行
    assert "管线进度" in tm.task_projection(sid)


def test_plan_object_stored_replaced_and_projected(session_dir: Path) -> None:
    """task.plan：结构化计划对象落盘、整对象替换、投影可见。"""
    sid = "tplan"
    tm.ensure_worker_task(sid, goal="想策略")
    tm.patch_task(
        sid,
        plan={"kind": "test", "one_liner": "科技股站上20日均线且放量", "pool": "科技股"},
    )
    task = tm.get_task(sid)
    assert task is not None
    assert task["plan"]["one_liner"] == "科技股站上20日均线且放量"
    assert "计划对象" in tm.task_projection(sid)
    # 整对象替换（revise 语义）
    tm.patch_task(sid, plan={"kind": "test", "one_liner": "改成60日均线再验证"})
    assert tm.get_task(sid)["plan"]["one_liner"] == "改成60日均线再验证"
    # 非法形状被清洗；落盘持久
    tm.patch_task(sid, plan={"one_liner": "ok", "weird": {"a": 1}})
    state = store.load_state(sid)
    assert state["task"]["plan"]["one_liner"] == "ok"
    assert "weird" not in state["task"]["plan"]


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

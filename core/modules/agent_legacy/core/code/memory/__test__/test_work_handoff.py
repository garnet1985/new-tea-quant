"""跨 lane handoff：begin / complete / ensure 沿用。"""

from __future__ import annotations

from pathlib import Path

import pytest

from core.modules.agent_legacy.core.code.executor.worker.work_lanes import resolve_work_tool_gate
from core.modules.agent_legacy.core.code.memory import session_store as store
from core.modules.agent_legacy.core.code.memory import task_memory as tm


@pytest.fixture()
def session_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "sessions"
    monkeypatch.setattr(store, "sessions_root", lambda: root)
    return root


def test_begin_and_complete_handoff(session_dir: Path) -> None:
    sid = "handoff_ut"
    tm.open_task(sid, kind="strategy.author", goal="做个均线策略")
    out = tm.begin_work_handoff(
        sid, to_kind="tag.author", reason="需要先沉淀标签"
    )
    assert out.get("ok") is True
    assert out.get("work_gate_switched") is True
    assert out.get("work_lane") == "tag"
    assert out.get("work_kind") == "author"
    cur = tm.get_task(sid)
    assert cur is not None
    assert cur["kind"] == "tag.author"
    assert tm.handoff_active(cur)
    assert cur["binding"].get(tm.BIND_RESUME_KIND) == "strategy.author"

    lane, kind, allow, force = resolve_work_tool_gate(
        "继续写标签",
        continues=False,
        existing_task_kind=cur["kind"],
        handoff_resume=True,
    )
    assert lane == "tag"
    assert kind == "author"
    assert force is True
    assert allow is not None
    assert "create_tag" in allow

    done = tm.complete_work_handoff(sid, note="标签已建")
    assert done.get("ok") is True
    assert done.get("work_gate_switched") is True
    assert done.get("work_lane") == "strategy"
    assert done.get("work_kind") == "author"
    cur2 = tm.get_task(sid)
    assert cur2 is not None
    assert cur2["kind"] == "strategy.author"
    assert not tm.handoff_active(cur2)


def test_ensure_keeps_task_during_handoff(session_dir: Path) -> None:
    sid = "handoff_keep"
    tm.open_task(sid, kind="strategy.ideate", goal="策略点子")
    tm.begin_work_handoff(sid, to_kind="data_ext.table", reason="要用户表")
    before = tm.get_task(sid)
    assert before is not None
    tid = before["id"]
    tm.ensure_worker_task(
        sid,
        goal="帮我建一张 cust 表",
        continues=False,
        kind="strategy.author",
    )
    after = tm.get_task(sid)
    assert after is not None
    assert after["id"] == tid
    assert after["kind"] == "data_ext.table"

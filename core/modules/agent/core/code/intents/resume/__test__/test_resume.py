"""resume：recover / next / clarify / restart / apologize。"""

from __future__ import annotations

from core.modules.agent.core.code.infra.memory import task_memory as tm
from core.modules.agent.core.code.intents.resume.candidates import (
    BRANCH_NEXT,
    BRANCH_RECOVER,
    BRANCH_UNKNOWN,
    pick_branch,
)
from core.modules.agent.core.code.intents.resume.run import run
from core.modules.agent.core.code.policy.conf import RESUME_CLARIFY_MAX


def test_pick_recover_over_next():
    task = {
        "status": "interrupted",
        "goal": "回测 ma",
        "binding": {
            "resume_intent": "work",
            "resume_next": "work/run_backtest",
            "interrupt_reason": "error",
        },
        "facts": {"next_step": "work/other"},
    }
    cand = pick_branch(task, {})
    assert cand.branch == BRANCH_RECOVER
    assert cand.can_continue is True


def test_pick_next_step():
    task = {
        "status": "active",
        "goal": "多步计划",
        "facts": {"next_step": "work/scan"},
        "binding": {"resume_intent": "work"},
    }
    assert pick_branch(task, {}).branch == BRANCH_NEXT


def test_pick_unknown():
    assert pick_branch(None, {}).branch == BRANCH_UNKNOWN


def test_run_recover_handoff(tmp_path, monkeypatch):
    monkeypatch.setenv("NTQ_PROJECT_ROOT", str(tmp_path))
    # 避免写盘：直接 extras.task
    task = {
        "id": "t1",
        "status": "interrupted",
        "goal": "回测",
        "binding": {
            "resume_intent": "work",
            "resume_next": "work/run_backtest",
            "interrupt_reason": "error",
        },
    }
    out = run("继续", session_id="r1", extras={"task": task})
    assert out.status == "handoff"
    assert out.handoff_intent == "work"
    assert out.next == "work/run_backtest"


def test_run_recover_restart_when_not_enough():
    task = {
        "id": "t2",
        "status": "failed",
        "goal": "回测",
        "binding": {"resume_intent": "work", "interrupt_reason": "error"},
    }
    out = run(
        "继续",
        session_id="r2",
        short={"goal": "回测"},
        extras={"task": task, "resume_enough": False},
    )
    assert out.status == "handoff"
    assert out.short_patch.get("resume_mode") == "restart"


def test_run_recover_apologize_no_goal():
    task = {
        "id": "t3",
        "status": "failed",
        "goal": "",
        "binding": {"interrupt_reason": "context_cleared"},
    }
    out = run("继续", session_id="r3", short={}, extras={"task": task})
    assert out.status == "done"
    assert "抱歉" in (out.output or "")


def test_run_next_step():
    task = {
        "status": "active",
        "goal": "计划",
        "facts": {"next_step": "work/scan"},
        "binding": {"resume_intent": "work"},
    }
    out = run("下一步", session_id="r4", extras={"task": task})
    assert out.status == "handoff"
    assert out.next == "work/scan"


def test_ask_clarify_then_enough():
    out = run("继续", session_id="r5", extras={"task": None})
    assert out.status == "done"
    assert out.short_patch.get("resume_clarifying") is True

    out2 = run(
        "继续回测那个",
        session_id="r5",
        short={
            "resume_clarifying": True,
            "resume_clarify_count": 1,
            "resume_candidate": {"intent": "work", "next_id": "work/run"},
        },
        extras={"task": None, "resume_enough": True, "clarify_intent": "work"},
    )
    assert out2.status == "handoff"
    assert out2.handoff_intent == "work"


def test_ask_clarify_max_then_apologize():
    out = run(
        "继续",
        session_id="r6",
        short={
            "resume_clarifying": True,
            "resume_clarify_count": RESUME_CLARIFY_MAX,
        },
        extras={"task": None},
    )
    # count 已是 MAX，再 +1 超限 → apologize
    assert out.status == "done"
    assert "抱歉" in (out.output or "")


def test_mark_task_down_status(tmp_path, monkeypatch):
    from core.modules.agent.core.code.infra.memory import session_store as store

    root = tmp_path / "sessions"
    monkeypatch.setattr(store, "sessions_root", lambda: root)
    sid = "down1"
    tm.open_task(sid, kind="work", goal="扫市场")
    down = tm.mark_task_down(
        sid,
        reason="error",
        status="interrupted",
        resume_intent="work",
        resume_next="work/scan",
    )
    assert down is not None
    assert down["status"] == "interrupted"
    assert down["binding"]["resume_next"] == "work/scan"

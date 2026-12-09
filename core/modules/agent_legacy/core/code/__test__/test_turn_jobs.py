"""Agent 异步回合 + 心跳。"""

from __future__ import annotations

import time

import pytest

from core.modules.agent_legacy.core.code import turn_jobs as tj


@pytest.fixture(autouse=True)
def _clean_turns(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tj, "_TURNS", {})
    monkeypatch.setattr(tj, "_SESSION_ACTIVE", {})
    monkeypatch.setattr(tj, "TURN_HEARTBEAT_SEC", 0.05)


def test_start_and_progress_complete() -> None:
    def run_fn(text, *, session_id=None, provider_id=None):
        time.sleep(0.12)
        return {
            "reply": f"ok:{text}",
            "handoff": True,
            "catfood_spent": 1.5,
            "balance": 98.5,
        }

    started = tj.start_turn(
        content="测一下",
        session_id="s1",
        provider_id="ntq",
        run_fn=run_fn,
    )
    tid = started["turnId"]
    assert started["status"] == "running"

    deadline = time.time() + 2.0
    last = None
    while time.time() < deadline:
        last = tj.get_turn_progress(tid)
        assert last is not None
        if last["status"] == "completed":
            break
        time.sleep(0.05)
    assert last is not None
    assert last["status"] == "completed"
    assert last["reply"] == "ok:测一下"
    assert last["mode"] == "work"
    assert last["catfoodSpent"] == 1.5


def test_same_session_rejects_second_turn() -> None:
    gate = {"release": False}

    def run_fn(text, *, session_id=None, provider_id=None):
        while not gate["release"]:
            time.sleep(0.02)
        return {"reply": "done", "handoff": False}

    tj.start_turn(
        content="第一轮",
        session_id="s2",
        provider_id=None,
        run_fn=run_fn,
    )
    with pytest.raises(RuntimeError, match="上一轮"):
        tj.start_turn(
            content="第二轮",
            session_id="s2",
            provider_id=None,
            run_fn=run_fn,
        )
    gate["release"] = True
    deadline = time.time() + 2.0
    while time.time() < deadline:
        active = tj._SESSION_ACTIVE.get("s2")
        if not active:
            break
        time.sleep(0.05)

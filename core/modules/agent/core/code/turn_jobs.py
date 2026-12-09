"""DEPRECATED — 挂在 legacy ``pipeline`` 上的异步一轮；loop 接线后重做或删除。

原：Agent 一轮异步执行 + 心跳。
UI 用 start + progress 轮询，避免开发代理 / 中间层掐断长同步 POST。
本机进程内登记；不入 job_pipeline（一轮对话不是策略任务槽）。
"""

from __future__ import annotations

import threading
import time
import uuid
from typing import Any, Callable, Dict, Optional

from core.modules.agent.core.code.policy.conf import (
    TURN_HEARTBEAT_SEC,
    TURN_JOB_TTL_SEC,
    TURN_MAX_IN_FLIGHT,
)

RunFn = Callable[..., Dict[str, Any]]

_LOCK = threading.RLock()
_TURNS: Dict[str, Dict[str, Any]] = {}
_SESSION_ACTIVE: Dict[str, str] = {}  # session_id -> turn_id


def start_turn(
    *,
    content: str,
    session_id: str,
    provider_id: Optional[str],
    run_fn: RunFn,
) -> Dict[str, Any]:
    """开一轮后台执行；立刻返回 turnId。同会话已有进行中则拒绝。"""
    text = str(content or "").strip()
    sid = str(session_id or "").strip() or "default"
    if not text:
        raise ValueError("消息不能为空")

    with _LOCK:
        _gc_locked()
        if len([t for t in _TURNS.values() if t.get("status") == "running"]) >= TURN_MAX_IN_FLIGHT:
            raise RuntimeError("助理忙碌中，请稍后再试")
        active = _SESSION_ACTIVE.get(sid)
        if active and str((_TURNS.get(active) or {}).get("status") or "") == "running":
            raise RuntimeError("上一轮还在进行，请等结束后再发")

        turn_id = uuid.uuid4().hex
        now = time.time()
        _TURNS[turn_id] = {
            "turn_id": turn_id,
            "session_id": sid,
            "status": "running",
            "phase": "accepted",
            "updated_at": now,
            "started_at": now,
            "error": "",
            "result": None,
        }
        _SESSION_ACTIVE[sid] = turn_id

    def _worker() -> None:
        stop = threading.Event()

        def _beat() -> None:
            while not stop.wait(float(TURN_HEARTBEAT_SEC)):
                touch_turn(turn_id, phase="working")

        beater = threading.Thread(
            target=_beat, name=f"agent-turn-beat-{turn_id[:8]}", daemon=True
        )
        beater.start()
        touch_turn(turn_id, phase="running")
        try:
            outcome = run_fn(
                text, session_id=sid, provider_id=provider_id
            )
            finish_turn(turn_id, result=outcome if isinstance(outcome, dict) else {})
        except Exception as exc:  # noqa: BLE001 — 收口到 progress
            fail_turn(turn_id, error=str(exc) or "Agent 执行失败")
        finally:
            stop.set()

    threading.Thread(
        target=_worker, name=f"agent-turn-{turn_id[:8]}", daemon=True
    ).start()
    return progress_payload(turn_id) or {
        "turnId": turn_id,
        "sessionId": sid,
        "status": "running",
        "phase": "accepted",
    }


def touch_turn(turn_id: str, *, phase: Optional[str] = None) -> None:
    tid = str(turn_id or "").strip()
    with _LOCK:
        row = _TURNS.get(tid)
        if not row or row.get("status") != "running":
            return
        row["updated_at"] = time.time()
        if phase:
            row["phase"] = str(phase)


def finish_turn(turn_id: str, *, result: Dict[str, Any]) -> None:
    tid = str(turn_id or "").strip()
    with _LOCK:
        row = _TURNS.get(tid)
        if not row:
            return
        row["status"] = "completed"
        row["phase"] = "done"
        row["updated_at"] = time.time()
        row["result"] = dict(result or {})
        row["error"] = ""
        sid = str(row.get("session_id") or "")
        if sid and _SESSION_ACTIVE.get(sid) == tid:
            _SESSION_ACTIVE.pop(sid, None)


def fail_turn(turn_id: str, *, error: str) -> None:
    tid = str(turn_id or "").strip()
    with _LOCK:
        row = _TURNS.get(tid)
        if not row:
            return
        row["status"] = "failed"
        row["phase"] = "error"
        row["updated_at"] = time.time()
        row["error"] = str(error or "Agent 执行失败")
        row["result"] = None
        sid = str(row.get("session_id") or "")
        if sid and _SESSION_ACTIVE.get(sid) == tid:
            _SESSION_ACTIVE.pop(sid, None)


def get_turn_progress(turn_id: str) -> Optional[Dict[str, Any]]:
    return progress_payload(str(turn_id or "").strip())


def progress_payload(turn_id: str) -> Optional[Dict[str, Any]]:
    tid = str(turn_id or "").strip()
    with _LOCK:
        row = _TURNS.get(tid)
        if not row:
            return None
        status = str(row.get("status") or "")
        out: Dict[str, Any] = {
            "turnId": tid,
            "sessionId": str(row.get("session_id") or "default"),
            "status": status,
            "phase": str(row.get("phase") or ""),
            "updatedAt": float(row.get("updated_at") or 0),
            "startedAt": float(row.get("started_at") or 0),
            "alive": status == "running",
        }
        if status == "completed":
            result = row.get("result") if isinstance(row.get("result"), dict) else {}
            out["reply"] = str(result.get("reply") or "")
            mode = str(result.get("mode") or ("work" if result.get("handoff") else "ask"))
            out["mode"] = mode
            try:
                out["catfoodSpent"] = round(
                    max(0.0, float(result.get("catfood_spent") or 0)), 2
                )
            except (TypeError, ValueError):
                out["catfoodSpent"] = 0.0
            balance = result.get("balance")
            try:
                out["balance"] = (
                    None if balance is None else round(max(0.0, float(balance)), 2)
                )
            except (TypeError, ValueError):
                out["balance"] = None
        elif status == "failed":
            out["error"] = str(row.get("error") or "Agent 执行失败")
        return out


def _gc_locked() -> None:
    now = time.time()
    ttl = float(TURN_JOB_TTL_SEC)
    dead = [
        tid
        for tid, row in _TURNS.items()
        if row.get("status") != "running"
        and now - float(row.get("updated_at") or 0) > ttl
    ]
    for tid in dead:
        row = _TURNS.pop(tid, None)
        if not row:
            continue
        sid = str(row.get("session_id") or "")
        if sid and _SESSION_ACTIVE.get(sid) == tid:
            _SESSION_ACTIVE.pop(sid, None)


__all__ = [
    "fail_turn",
    "finish_turn",
    "get_turn_progress",
    "progress_payload",
    "start_turn",
    "touch_turn",
]

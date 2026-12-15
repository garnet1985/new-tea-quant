"""Agent 一轮异步执行 + 心跳。

UI 用 start + progress 轮询，避免开发代理 / 中间层掐断长同步 POST。
本机进程内登记；不入 job_pipeline（一轮对话不是策略任务槽）。
"""

from __future__ import annotations

import threading
import time
import uuid
from typing import Any, Callable, Dict, Optional

from core.modules.agent.core.infra.llm.turn_context import (
    reset_progress_turn_id,
    set_progress_turn_id,
)

from core.modules.agent.core.policy.conf import (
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
            "step": "正在开始",
            "tool_count": 0,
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
                touch_turn(turn_id)

        beater = threading.Thread(
            target=_beat, name=f"agent-turn-beat-{turn_id[:8]}", daemon=True
        )
        beater.start()
        progress_token = set_progress_turn_id(turn_id)
        try:
            outcome = run_fn(
                text, session_id=sid, provider_id=provider_id
            )
            finish_turn(turn_id, result=outcome if isinstance(outcome, dict) else {})
        except Exception as exc:  # noqa: BLE001 — 收口到 progress
            fail_turn(turn_id, error=str(exc) or "Agent 执行失败")
        finally:
            reset_progress_turn_id(progress_token)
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


def note_step(label: str) -> None:
    """记下当前正在做的事。没有进度回合时什么都不做。"""
    from core.modules.agent.core.infra.llm.turn_context import get_progress_turn_id

    text = str(label or "").strip()
    if not text:
        return
    _set_activity(get_progress_turn_id(), step=text, count_tool=False)


# LLM 决策点进度文案 SSOT：infra 层只报 phase/intent 枚举，UI 话术统一在本层
_LLM_STEP_LABELS = {
    "navigate": "正在判断要做哪一类事",
    "explain_doc_select": "正在挑选相关文档",
    "explain_synth": "正在整理答案",
    "present": "正在整理版式",
}


def note_llm_progress(intent: str, phase: str = "") -> None:
    """LLM 决策点进度（含 complete_result 路径：分流 / 选卡 / 合成都有进度）。"""
    key = str(intent or "").strip()
    label = _LLM_STEP_LABELS.get(key)
    if not label:
        ph = str(phase or "").strip().lower()
        if ph == "navigate":
            label = _LLM_STEP_LABELS["navigate"]
        elif ph == "act" or key:
            label = "正在思考下一步"
    if label:
        note_step(label)


def note_tool(name: str, arguments: Optional[Dict[str, Any]] = None) -> None:
    """记一次真实工具调用，并换成这一步的说明。"""
    from core.modules.agent.core.infra.llm.turn_context import get_progress_turn_id

    _set_activity(
        get_progress_turn_id(),
        step=_tool_step_label(name, arguments),
        count_tool=True,
    )


def _set_activity(turn_id: str, *, step: str, count_tool: bool) -> None:
    tid = str(turn_id or "").strip()
    if not tid:
        return
    with _LOCK:
        row = _TURNS.get(tid)
        if not row or row.get("status") != "running":
            return
        row["step"] = str(step or "").strip() or str(row.get("step") or "")
        if count_tool:
            row["tool_count"] = int(row.get("tool_count") or 0) + 1
        row["phase"] = "running"
        row["updated_at"] = time.time()


def _tool_step_label(name: str, arguments: Optional[Dict[str, Any]]) -> str:
    tool = str(name or "").strip()
    args = arguments if isinstance(arguments, dict) else {}
    action = str(args.get("action") or args.get("job") or "").strip().lower()
    specific = {
        ("strategy_ops", "create"): "正在创建策略目录",
        ("strategy_ops", "write"): "正在写策略文件",
        ("strategy_ops", "patch"): "正在修改策略条件",
        ("strategy_ops", "validate"): "正在校验策略",
        ("strategy_ops", "enable"): "正在启用策略",
        ("start_strategy_job", "enumerate"): "正在跑机会盘点",
        ("start_strategy_job", "price_factor"): "正在跑价格回测",
        ("start_strategy_job", "portfolio"): "正在跑资金模拟",
        ("start_strategy_job", "scan"): "正在扫描机会",
        ("tag_ops", "create"): "正在创建标签",
        ("tag_ops", "write"): "正在写标签",
        ("tag_ops", "validate"): "正在校验标签",
        ("tag_ops", "start"): "正在计算标签",
    }
    hit = specific.get((tool, action))
    if hit:
        return hit
    generic = {
        "strategy_ops": "正在处理策略文件",
        "start_strategy_job": "正在启动回测",
        "read_report": "正在读取报告",
        "read_file": "正在读文件",
        "list_dir": "正在查看目录",
        "search_files": "正在搜索文件",
        "search_knowledge": "正在查产品说明",
        "web_search": "正在搜索",
        "read_url": "正在打开网页",
        "get_spot_quote": "正在查报价",
    }
    return generic.get(tool) or (f"正在调用{tool}" if tool else "正在执行")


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
        started = float(row.get("started_at") or 0)
        out: Dict[str, Any] = {
            "turnId": tid,
            "sessionId": str(row.get("session_id") or "default"),
            "status": status,
            "phase": str(row.get("phase") or ""),
            "step": str(row.get("step") or ""),
            "toolCount": int(row.get("tool_count") or 0),
            "elapsedMs": int(max(0.0, time.time() - started) * 1000) if started else 0,
            "updatedAt": float(row.get("updated_at") or 0),
            "startedAt": started,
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
            frames = result.get("pending_frames")
            if isinstance(frames, dict):
                out["pendingFrames"] = frames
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
    "note_step",
    "note_llm_progress",
    "note_tool",
    "start_turn",
    "touch_turn",
]

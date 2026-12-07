"""Task + Recent 记忆（M1）：开闭、绑定、投影。"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from core.modules.agent.core.code.conf.conf import (
    DEFAULT_SESSION_ID,
    RECENT_TASK_CARD_LIMIT,
    TASK_GOAL_MAX_CHARS,
    TASK_ONE_LINER_MAX_CHARS,
    TASK_STATUSES,
)


def empty_task() -> Dict[str, Any]:
    return {
        "id": "",
        "kind": "",
        "goal": "",
        "binding": {},
        "pending": "",
        "milestones": [],
        "facts": {},
        "working_digest": "",
        "status": "active",
    }


def normalize_task(raw: Any) -> Optional[Dict[str, Any]]:
    if raw is None:
        return None
    if not isinstance(raw, dict):
        return None
    if not str(raw.get("id") or "").strip() and not str(raw.get("goal") or "").strip():
        # 空壳当无任务
        if not raw.get("pending") and not raw.get("facts") and not raw.get("binding"):
            return None
    base = empty_task()
    base["id"] = str(raw.get("id") or "").strip()
    base["kind"] = str(raw.get("kind") or "").strip()
    base["goal"] = _clip(str(raw.get("goal") or "").strip(), TASK_GOAL_MAX_CHARS)
    binding = raw.get("binding")
    if isinstance(binding, dict):
        base["binding"] = {
            str(k): str(v).strip()
            for k, v in binding.items()
            if str(k).strip() and v not in (None, "")
        }
    base["pending"] = str(raw.get("pending") or "").strip()
    milestones = raw.get("milestones")
    if isinstance(milestones, list):
        base["milestones"] = [str(x).strip() for x in milestones if str(x).strip()][:20]
    facts = raw.get("facts")
    if isinstance(facts, dict):
        base["facts"] = {
            str(k): v for k, v in facts.items() if str(k).strip() and v is not None
        }
    base["working_digest"] = str(raw.get("working_digest") or "").strip()
    status = str(raw.get("status") or "active").strip()
    base["status"] = status if status in TASK_STATUSES else "active"
    return base


def normalize_recent(raw: Any) -> List[Dict[str, Any]]:
    if not isinstance(raw, list):
        return []
    out: List[Dict[str, Any]] = []
    for item in raw:
        card = _normalize_card(item)
        if card:
            out.append(card)
    return out[-RECENT_TASK_CARD_LIMIT:]


def get_task(session_id: str = DEFAULT_SESSION_ID) -> Optional[Dict[str, Any]]:
    from core.modules.agent.core.code.memory.session_store import load_state

    return normalize_task(load_state(session_id).get("task"))


def get_recent_cards(session_id: str = DEFAULT_SESSION_ID) -> List[Dict[str, Any]]:
    from core.modules.agent.core.code.memory.session_store import load_state

    return normalize_recent(load_state(session_id).get("recent"))


def open_task(
    session_id: str = DEFAULT_SESSION_ID,
    *,
    kind: str,
    goal: str,
) -> Dict[str, Any]:
    """开新 Task；若已有 active/blocked，先关闭旧任务。"""
    from core.modules.agent.core.code.memory.session_store import load_state, save_state

    state = load_state(session_id)
    current = normalize_task(state.get("task"))
    if current and current.get("status") in ("active", "blocked_confirm"):
        _close_into_state(state, status="done", one_liner="换题关闭")
    task = empty_task()
    task["id"] = uuid.uuid4().hex[:12]
    task["kind"] = str(kind or "").strip() or "worker"
    task["goal"] = _clip(str(goal or "").strip(), TASK_GOAL_MAX_CHARS)
    task["status"] = "active"
    state["task"] = task
    save_state(state, session_id)
    return task


def ensure_worker_task(
    session_id: str = DEFAULT_SESSION_ID,
    *,
    goal: str,
    continues: bool = False,
) -> Dict[str, Any]:
    """worker 入口：同目标续开；换题则闭旧开新。

    ``continues`` 为真时，已有进行中的任务就沿用，不因这句措辞不同而另开。
    """
    g = _clip(str(goal or "").strip(), TASK_GOAL_MAX_CHARS)
    cur = get_task(session_id)
    if cur and cur.get("status") in ("active", "blocked_confirm"):
        if continues or not g or cur.get("goal") == g:
            return cur
        return open_task(session_id, kind="worker", goal=g)
    return open_task(session_id, kind="worker", goal=g or "worker")


def close_task(
    session_id: str = DEFAULT_SESSION_ID,
    *,
    status: str = "done",
    one_liner: str = "",
    metrics: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    from core.modules.agent.core.code.memory.session_store import load_state, save_state

    state = load_state(session_id)
    card = _close_into_state(
        state, status=status, one_liner=one_liner, metrics=metrics
    )
    save_state(state, session_id)
    return card


def patch_task(
    session_id: str = DEFAULT_SESSION_ID,
    *,
    pending: Optional[str] = None,
    status: Optional[str] = None,
    binding_updates: Optional[Dict[str, Any]] = None,
    facts_updates: Optional[Dict[str, Any]] = None,
    milestone: Optional[str] = None,
    working_digest: Optional[str] = None,
    goal: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    from core.modules.agent.core.code.memory.session_store import load_state, save_state

    state = load_state(session_id)
    task = normalize_task(state.get("task"))
    if task is None:
        if pending is None and not binding_updates and not facts_updates:
            return None
        task = empty_task()
        task["id"] = uuid.uuid4().hex[:12]
        task["kind"] = "worker"
        task["status"] = "active"
    if pending is not None:
        task["pending"] = str(pending or "").strip()
        if task["pending"]:
            task["status"] = "blocked_confirm"
        elif task.get("status") == "blocked_confirm":
            task["status"] = "active"
    if status is not None:
        key = str(status or "").strip()
        if key in TASK_STATUSES:
            task["status"] = key
    if goal is not None:
        task["goal"] = _clip(str(goal or "").strip(), TASK_GOAL_MAX_CHARS)
    if binding_updates:
        binding = dict(task.get("binding") or {})
        for k, v in binding_updates.items():
            name = str(k or "").strip()
            if not name:
                continue
            if v in (None, ""):
                binding.pop(name, None)
            else:
                binding[name] = str(v).strip()
        task["binding"] = binding
    if facts_updates:
        facts = dict(task.get("facts") or {})
        for k, v in facts_updates.items():
            name = str(k or "").strip()
            if not name:
                continue
            if v is None or v == "":
                facts.pop(name, None)
            else:
                facts[name] = v
        task["facts"] = facts
    if milestone:
        text = str(milestone).strip()
        if text:
            ms = list(task.get("milestones") or [])
            ms.append(text)
            task["milestones"] = ms[-20:]
    if working_digest is not None:
        task["working_digest"] = str(working_digest or "").strip()
    state["task"] = task
    save_state(state, session_id)
    return task


def sync_after_worker_reply(
    session_id: str,
    *,
    reply: str,
) -> None:
    """交付 reply 后：有 pending → blocked；否则 done 并写 Recent。"""
    task = get_task(session_id)
    if not task:
        return
    if task.get("pending"):
        patch_task(session_id, status="blocked_confirm")
        return
    metrics = dict(task.get("facts") or {})
    close_task(
        session_id,
        status="done",
        one_liner=_clip(str(reply or "").strip(), TASK_ONE_LINER_MAX_CHARS),
        metrics=metrics or None,
    )


def task_projection(session_id: str = DEFAULT_SESSION_ID) -> str:
    task = get_task(session_id)
    if not task:
        return ""
    lines: List[str] = ["当前任务："]
    lines.append(
        f"- {task.get('kind') or '?'} {task.get('id') or '?'} "
        f"({task.get('status') or '?'})"
    )
    if task.get("goal"):
        lines.append(f"- 目标：{task['goal']}")
    binding = task.get("binding") if isinstance(task.get("binding"), dict) else {}
    if binding.get("strategy_key"):
        lines.append(f"- 策略：{binding['strategy_key']}")
    if binding.get("tag_key"):
        lines.append(f"- 标签：{binding['tag_key']}")
    if binding.get("table_key"):
        lines.append(f"- 表：{binding['table_key']}")
    if task.get("pending"):
        lines.append(f"- 待确认：{task['pending']}")
    facts = task.get("facts") if isinstance(task.get("facts"), dict) else {}
    if facts:
        import json

        lines.append("已告知用户的数字：" + json.dumps(facts, ensure_ascii=False))
    digest = str(task.get("working_digest") or "").strip()
    if digest:
        lines.append(f"- 摘要：{digest[:400]}")
    return "\n".join(lines)


def recent_projection(
    session_id: str = DEFAULT_SESSION_ID, *, limit: int = 2
) -> str:
    cards = get_recent_cards(session_id)
    if not cards:
        return ""
    take = cards[-max(1, int(limit)) :]
    lines: List[str] = ["最近任务卡："]
    for card in take:
        bits = [
            str(card.get("kind") or "?"),
            str(card.get("goal") or "")[:80],
        ]
        one = str(card.get("one_liner") or "").strip()
        if one:
            bits.append(one[:80])
        binding = card.get("binding") if isinstance(card.get("binding"), dict) else {}
        key = binding.get("strategy_key") or binding.get("tag_key") or ""
        if key:
            bits.append(str(key))
        lines.append("- " + " · ".join(b for b in bits if b))
    return "\n".join(lines)


def migrate_flat_into_task(raw: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """旧 state 顶层 strategy_key/pending/facts/last_task → Task（一次性）。"""
    if isinstance(raw.get("task"), dict) and (
        raw["task"].get("id") or raw["task"].get("goal") or raw["task"].get("pending")
    ):
        return normalize_task(raw["task"])
    strategy_key = str(raw.get("strategy_key") or "").strip()
    tag_key = str(raw.get("tag_key") or "").strip()
    table_key = str(raw.get("table_key") or "").strip()
    pending = str(raw.get("pending") or "").strip()
    facts = raw.get("facts") if isinstance(raw.get("facts"), dict) else {}
    facts = {
        str(k): v
        for k, v in facts.items()
        if str(k).strip() and v is not None and str(k) != "redline_guided"
    }
    last = raw.get("last_task") if isinstance(raw.get("last_task"), dict) else {}
    if not (strategy_key or tag_key or table_key or pending or facts or last.get("task_id")):
        return None
    task = empty_task()
    task["id"] = str(last.get("task_id") or "").strip() or uuid.uuid4().hex[:12]
    task["kind"] = str(last.get("kind") or "").strip() or "worker"
    status = str(last.get("status") or "").strip()
    task["status"] = status if status in TASK_STATUSES else ("blocked_confirm" if pending else "active")
    task["pending"] = pending
    binding: Dict[str, str] = {}
    if strategy_key:
        binding["strategy_key"] = strategy_key
    if tag_key:
        binding["tag_key"] = tag_key
    if table_key:
        binding["table_key"] = table_key
    task["binding"] = binding
    task["facts"] = facts
    return task


def _close_into_state(
    state: Dict[str, Any],
    *,
    status: str,
    one_liner: str = "",
    metrics: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    task = normalize_task(state.get("task"))
    if not task:
        state["task"] = None
        return None
    st = str(status or "done").strip()
    if st not in TASK_STATUSES:
        st = "done"
    card = {
        "task_id": task.get("id") or "",
        "kind": task.get("kind") or "",
        "goal": task.get("goal") or "",
        "binding": dict(task.get("binding") or {}),
        "metrics": dict(metrics) if isinstance(metrics, dict) else dict(task.get("facts") or {}),
        "one_liner": _clip(str(one_liner or "").strip(), TASK_ONE_LINER_MAX_CHARS),
        "closed_at": datetime.now(timezone.utc).isoformat(),
        "status": st,
    }
    recent = normalize_recent(state.get("recent"))
    recent.append(card)
    state["recent"] = recent[-RECENT_TASK_CARD_LIMIT:]
    state["task"] = None
    return card


def _normalize_card(raw: Any) -> Optional[Dict[str, Any]]:
    if not isinstance(raw, dict):
        return None
    task_id = str(raw.get("task_id") or "").strip()
    if not task_id and not str(raw.get("goal") or "").strip():
        return None
    binding = raw.get("binding") if isinstance(raw.get("binding"), dict) else {}
    metrics = raw.get("metrics") if isinstance(raw.get("metrics"), dict) else {}
    return {
        "task_id": task_id,
        "kind": str(raw.get("kind") or "").strip(),
        "goal": _clip(str(raw.get("goal") or "").strip(), TASK_GOAL_MAX_CHARS),
        "binding": {
            str(k): str(v).strip()
            for k, v in binding.items()
            if str(k).strip() and v not in (None, "")
        },
        "metrics": {
            str(k): v for k, v in metrics.items() if str(k).strip() and v is not None
        },
        "one_liner": _clip(
            str(raw.get("one_liner") or "").strip(), TASK_ONE_LINER_MAX_CHARS
        ),
        "closed_at": str(raw.get("closed_at") or "").strip(),
        "status": str(raw.get("status") or "done").strip(),
    }


def _clip(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[: max(0, int(limit))].rstrip()


__all__ = [
    "close_task",
    "empty_task",
    "ensure_worker_task",
    "get_recent_cards",
    "get_task",
    "migrate_flat_into_task",
    "normalize_recent",
    "normalize_task",
    "open_task",
    "patch_task",
    "recent_projection",
    "sync_after_worker_reply",
    "task_projection",
]

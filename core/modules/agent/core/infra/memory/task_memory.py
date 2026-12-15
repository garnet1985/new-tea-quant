"""Task + Recent 记忆（M1）：开闭、绑定、投影。"""

from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from core.modules.agent.core.policy.conf import (
    DEFAULT_SESSION_ID,
    LIVE_PENDING_MAX,
    RECENT_TASK_CARD_LIMIT,
    TASK_GOAL_MAX_CHARS,
    TASK_ONE_LINER_MAX_CHARS,
    TASK_STAGE_ORDER,
    TASK_STAGES,
    TASK_STATUSES,
)


def empty_task() -> Dict[str, Any]:
    return {
        "id": "",
        "kind": "",
        "goal": "",
        "binding": {},
        "pending": "",
        "stage": "",
        "plan": {},
        "milestones": [],
        "facts": {},
        "working_digest": "",
        "status": "active",
        "touched_at": 0,
    }


def _normalize_plan(raw: Any) -> Dict[str, Any]:
    """task.plan 通用规范化（字符串截断 / defaults 列表）。

    schema 语义（字段名、合格判定）在 ``intents/work/plan_object``；
    这里只保证落盘形状稳定，避免 infra 反向依赖 intents。
    """
    if not isinstance(raw, dict):
        return {}
    out: Dict[str, Any] = {}
    for key, val in raw.items():
        name = str(key or "").strip()
        if not name:
            continue
        if isinstance(val, str):
            text = val.strip()
            if text:
                out[name] = text[:400]
        elif isinstance(val, list):
            items = [str(x).strip()[:120] for x in val if str(x or "").strip()]
            if items:
                out[name] = items[:8]
    return out


def normalize_task(raw: Any) -> Optional[Dict[str, Any]]:
    if raw is None:
        return None
    if not isinstance(raw, dict):
        return None
    if not str(raw.get("id") or "").strip() and not str(raw.get("goal") or "").strip():
        # 空壳当无任务
        if (
            not raw.get("pending")
            and not raw.get("facts")
            and not raw.get("binding")
            and not raw.get("stage")
            and not raw.get("plan")
        ):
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
    stage = str(raw.get("stage") or "").strip()
    base["stage"] = stage if stage in TASK_STAGES else ""
    milestones = raw.get("milestones")
    if isinstance(milestones, list):
        base["milestones"] = [str(x).strip() for x in milestones if str(x).strip()][:20]
    facts = raw.get("facts")
    if isinstance(facts, dict):
        base["facts"] = {
            str(k): v for k, v in facts.items() if str(k).strip() and v is not None
        }
    base["working_digest"] = str(raw.get("working_digest") or "").strip()
    base["plan"] = _normalize_plan(raw.get("plan"))
    status = str(raw.get("status") or "active").strip()
    base["status"] = status if status in TASK_STATUSES else "active"
    try:
        base["touched_at"] = int(raw.get("touched_at") or 0)
    except (TypeError, ValueError):
        base["touched_at"] = 0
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
    from core.modules.agent.core.infra.memory.session_store import load_state

    return normalize_task(load_state(session_id).get("task"))


def get_recent_cards(session_id: str = DEFAULT_SESSION_ID) -> List[Dict[str, Any]]:
    from core.modules.agent.core.infra.memory.session_store import load_state

    return normalize_recent(load_state(session_id).get("recent"))


def open_task(
    session_id: str = DEFAULT_SESSION_ID,
    *,
    kind: str,
    goal: str,
) -> Dict[str, Any]:
    """开新 Task。已有进行中的任务搁到架子上，不收成最近任务，直到活的超过 3 件。"""
    from core.modules.agent.core.infra.memory.session_store import load_state, save_state

    state = load_state(session_id)
    current = normalize_task(state.get("task"))
    if current and current.get("status") in ("active", "blocked_confirm"):
        _shelve_focus(state)
        _fit_shelf(state, LIVE_PENDING_MAX - 1)
    task = empty_task()
    task["id"] = uuid.uuid4().hex[:12]
    task["kind"] = str(kind or "").strip() or "worker"
    task["goal"] = _clip(str(goal or "").strip(), TASK_GOAL_MAX_CHARS)
    task["status"] = "active"
    _touch(task)
    state["task"] = task
    save_state(state, session_id)
    return task


# 跨 lane handoff：binding 键（strategy → tag/data_* → 接回）
BIND_RESUME_KIND = "resume_kind"
BIND_RESUME_GOAL = "resume_goal"
BIND_HANDOFF_REASON = "handoff_reason"
BIND_HANDOFF_FROM = "handoff_from_kind"


def handoff_active(task: Optional[Dict[str, Any]]) -> bool:
    if not task:
        return False
    binding = task.get("binding") if isinstance(task.get("binding"), dict) else {}
    return bool(str(binding.get(BIND_RESUME_KIND) or "").strip())


def ensure_worker_task(
    session_id: str = DEFAULT_SESSION_ID,
    *,
    goal: str,
    continues: bool = False,
    kind: str = "worker",
    binding_updates: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """worker 入口：同目标续开；换题则把旧的搁到架子上。

    ``continues`` 为真时，已有进行中的任务就沿用，不因这句措辞不同而另开。
    跨 lane handoff 进行中（binding.resume_kind）同样沿用，避免专科作业换措辞丢接回点。
    ``kind`` / ``binding_updates`` 在新开或换题时写入；续用时只可选补 binding。
    """
    g = _clip(str(goal or "").strip(), TASK_GOAL_MAX_CHARS)
    task_kind = str(kind or "").strip() or "worker"
    cur = get_task(session_id)
    if cur and cur.get("status") in ("active", "blocked_confirm"):
        if continues or handoff_active(cur) or not g or cur.get("goal") == g:
            if binding_updates:
                patched = patch_task(
                    session_id, binding_updates=binding_updates
                )
                return patched or cur
            return cur
        task = open_task(session_id, kind=task_kind, goal=g)
        if binding_updates:
            patched = patch_task(session_id, binding_updates=binding_updates)
            return patched or task
        return task
    task = open_task(session_id, kind=task_kind, goal=g or "worker")
    if binding_updates:
        patched = patch_task(session_id, binding_updates=binding_updates)
        return patched or task
    return task


def begin_work_handoff(
    session_id: str = DEFAULT_SESSION_ID,
    *,
    to_kind: str,
    reason: str = "",
) -> Dict[str, Any]:
    """切到专科 Task.kind，并记下接回点。``to_kind`` 形如 ``tag.author``。"""
    target = str(to_kind or "").strip()
    if "." not in target:
        return {"ok": False, "error": "to_kind 须为 lane.kind，例如 tag.author"}
    cur = get_task(session_id)
    if not cur or cur.get("status") not in ("active", "blocked_confirm"):
        return {"ok": False, "error": "没有进行中的作业，无法转交"}
    if handoff_active(cur):
        return {
            "ok": False,
            "error": "已在转交中；先 complete_work_handoff 接回，或继续当前专科作业",
            "kind": cur.get("kind"),
        }
    from_kind = str(cur.get("kind") or "").strip() or "worker"
    resume_goal = str(cur.get("goal") or "").strip()
    why = _clip(str(reason or "").strip(), 200)
    patched = patch_task(
        session_id,
        kind=target,
        status="active",
        pending="",
        milestone=f"handoff→{target}" + (f"：{why}" if why else ""),
        binding_updates={
            BIND_RESUME_KIND: from_kind,
            BIND_RESUME_GOAL: resume_goal,
            BIND_HANDOFF_REASON: why or "专科作业",
            BIND_HANDOFF_FROM: from_kind,
            "lane": target.split(".", 1)[0],
            "work_kind": target.split(".", 1)[1],
        },
    )
    to_lane, _, to_rest = target.partition(".")
    return {
        "ok": True,
        "from_kind": from_kind,
        "to_kind": target,
        "resume_kind": from_kind,
        "reason": why,
        "work_gate_switched": True,
        "work_lane": to_lane,
        "work_kind": to_rest,
        "task": patched,
        "note": (
            "作业已转到专科 lane，本轮工具白名单已切换。"
            "请直接用新工具继续专科工作；完成后调用 complete_work_handoff 接回。"
            "可简短告知用户正在先做专科步骤。"
        ),
    }


def complete_work_handoff(
    session_id: str = DEFAULT_SESSION_ID,
    *,
    note: str = "",
) -> Dict[str, Any]:
    """专科做完后接回 resume_kind。"""
    cur = get_task(session_id)
    if not cur or not handoff_active(cur):
        return {"ok": False, "error": "当前没有可接回的转交（binding.resume_kind 为空）"}
    binding = dict(cur.get("binding") or {})
    resume = str(binding.get(BIND_RESUME_KIND) or "").strip()
    if not resume:
        return {"ok": False, "error": "resume_kind 为空"}
    specialist = str(cur.get("kind") or "").strip()
    extra = _clip(str(note or "").strip(), 200)
    lane, _, rest = resume.partition(".")
    patched = patch_task(
        session_id,
        kind=resume,
        status="active",
        pending="",
        milestone=f"handoff←{specialist}" + (f"：{extra}" if extra else ""),
        binding_updates={
            BIND_RESUME_KIND: None,
            BIND_RESUME_GOAL: None,
            BIND_HANDOFF_REASON: None,
            BIND_HANDOFF_FROM: None,
            "lane": lane or None,
            "work_kind": rest or None,
        },
    )
    return {
        "ok": True,
        "from_kind": specialist,
        "to_kind": resume,
        "work_gate_switched": True,
        "work_lane": lane,
        "work_kind": rest,
        "note": (
            "已接回原作业，本轮工具白名单已切换。"
            + (f" 摘要：{extra}" if extra else "")
            + " 请直接用原 lane 工具继续；可向用户说明专科结果。"
        ),
        "task": patched,
    }

def mark_task_down(
    session_id: str = DEFAULT_SESSION_ID,
    *,
    reason: str,
    status: str = "interrupted",
    resume_intent: str = "",
    resume_next: str = "",
) -> Optional[Dict[str, Any]]:
    """task down：未交付 output 的中断/失败，供 resume 续或重启。"""
    st = str(status or "interrupted").strip()
    if st not in ("interrupted", "failed"):
        st = "interrupted"
    why = _clip(str(reason or "").strip(), 200) or "unspecified"
    updates = {
        "interrupt_reason": why,
        "resume_intent": str(resume_intent or "").strip(),
        "resume_next": str(resume_next or "").strip(),
    }
    return patch_task(
        session_id,
        status=st,
        pending="",
        binding_updates=updates,
        milestone=f"task_down:{why}",
    )


def close_task(
    session_id: str = DEFAULT_SESSION_ID,
    *,
    status: str = "done",
    one_liner: str = "",
    metrics: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    from core.modules.agent.core.infra.memory.session_store import load_state, save_state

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
    kind: Optional[str] = None,
    stage: Optional[str] = None,
    plan: Optional[Dict[str, Any]] = None,
    binding_updates: Optional[Dict[str, Any]] = None,
    facts_updates: Optional[Dict[str, Any]] = None,
    milestone: Optional[str] = None,
    working_digest: Optional[str] = None,
    goal: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    from core.modules.agent.core.infra.memory.session_store import load_state, save_state

    state = load_state(session_id)
    task = normalize_task(state.get("task"))
    if task is None:
        if (
            pending is None
            and not binding_updates
            and not facts_updates
            and kind is None
            and stage is None
            and plan is None
        ):
            return None
        task = empty_task()
        task["id"] = uuid.uuid4().hex[:12]
        task["kind"] = "worker"
        task["status"] = "active"
    if kind is not None:
        key = str(kind or "").strip()
        if key:
            task["kind"] = key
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
    if stage is not None:
        key = str(stage or "").strip()
        if key in TASK_STAGES:
            cur = str(task.get("stage") or "")
            # 单调推进；write/patch 例外：旧 validate/结果作废，允许倒退回 written
            if key == "written" or (
                TASK_STAGE_ORDER.index(key) > TASK_STAGE_ORDER.index(cur)
            ):
                task["stage"] = key
    if plan is not None:
        # 整对象替换（对象小；revise 时由 harness 按新计划整体写入）
        task["plan"] = _normalize_plan(plan)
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
    _touch(task)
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
    from core.modules.agent.core.intents.work.strategy_plan import working_fact_oneliner

    one = working_fact_oneliner(session_id) or str(reply or "").strip()
    close_task(
        session_id,
        status="done",
        one_liner=one,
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
    stage = str(task.get("stage") or "").strip()
    if stage:
        lines.append(f"- 管线进度：{stage}")
    try:
        from core.modules.agent.core.intents.work.plan_object import plan_projection

        plan_text = plan_projection(task.get("plan"))
    except Exception:
        plan_text = ""
    if plan_text:
        lines.append(plan_text)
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
            bits.append(one)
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


def normalize_shelf(raw: Any) -> List[Dict[str, Any]]:
    if not isinstance(raw, list):
        return []
    out: List[Dict[str, Any]] = []
    for item in raw:
        task = normalize_task(item)
        if task:
            out.append(task)
    return out


def get_shelf(session_id: str = DEFAULT_SESSION_ID) -> List[Dict[str, Any]]:
    from core.modules.agent.core.infra.memory.session_store import load_state

    return normalize_shelf(load_state(session_id).get("shelf"))


def park_focus(session_id: str = DEFAULT_SESSION_ID) -> Optional[Dict[str, Any]]:
    """把栈顶搁到架子最前。没有栈顶时不动。活的超过 3 件才收成一行。"""
    from core.modules.agent.core.infra.memory.session_store import load_state, save_state

    state = load_state(session_id)
    current = normalize_task(state.get("task"))
    if not current:
        return None
    _shelve_focus(state)
    _fit_shelf(state, LIVE_PENDING_MAX)
    save_state(state, session_id)
    return current


def restore_shelf(
    session_id: str = DEFAULT_SESSION_ID,
    task_id: str = "",
) -> Optional[Dict[str, Any]]:
    """把架子上的一件放回栈顶。不指定 id 时，只在栈顶为空时取最近搁下的那件。"""
    from core.modules.agent.core.infra.memory.session_store import load_state, save_state

    state = load_state(session_id)
    focus = normalize_task(state.get("task"))
    shelf = normalize_shelf(state.get("shelf"))
    wanted = str(task_id or "").strip()
    if wanted:
        chosen = next((item for item in shelf if item.get("id") == wanted), None)
        if chosen is None:
            return None
        state["shelf"] = [item for item in shelf if item.get("id") != wanted]
        if focus:
            _shelve_focus(state)
        _touch(chosen)
        state["task"] = chosen
        _fit_shelf(state, LIVE_PENDING_MAX - 1)
    else:
        if focus or not shelf:
            return focus
        chosen = shelf[0]
        state["shelf"] = shelf[1:]
        _touch(chosen)
        state["task"] = chosen
    save_state(state, session_id)
    return normalize_task(state.get("task"))


def pending_frame_view(session_id: str = DEFAULT_SESSION_ID) -> Dict[str, Any]:
    """界面用：栈顶一句，架子上其余活的 pending。不进模型。"""

    def _line(task: Dict[str, Any]) -> Dict[str, str]:
        binding = task.get("binding") if isinstance(task.get("binding"), dict) else {}
        return {
            "id": str(task.get("id") or ""),
            "goal": str(task.get("goal") or ""),
            "strategy_key": str(binding.get("strategy_key") or ""),
            "pending": str(task.get("pending") or ""),
        }

    focus = get_task(session_id)
    shelf = get_shelf(session_id)
    if focus:
        shelf = shelf[: LIVE_PENDING_MAX - 1]
    return {
        "top": _line(focus) if focus else None,
        "shelf": [_line(item) for item in shelf],
    }


def _touch(task: Dict[str, Any]) -> None:
    task["touched_at"] = time.time_ns()


def _shelve_focus(state: Dict[str, Any]) -> None:
    task = normalize_task(state.get("task"))
    if not task:
        state["task"] = None
        return
    _touch(task)
    shelf = [
        item
        for item in normalize_shelf(state.get("shelf"))
        if item.get("id") != task.get("id")
    ]
    shelf.insert(0, task)
    state["shelf"] = shelf
    state["task"] = None


def _fit_shelf(state: Dict[str, Any], max_shelf: int) -> None:
    shelf = normalize_shelf(state.get("shelf"))
    while len(shelf) > max_shelf:
        victim = min(shelf, key=lambda item: int(item.get("touched_at") or 0))
        shelf = [item for item in shelf if item.get("id") != victim.get("id")]
        _fold_shelf_item(state, victim)
    state["shelf"] = shelf


def _fold_shelf_item(state: Dict[str, Any], task: Dict[str, Any]) -> None:
    binding = task.get("binding") if isinstance(task.get("binding"), dict) else {}
    key = str(binding.get("strategy_key") or binding.get("tag_key") or "").strip()
    where = str(
        task.get("working_digest") or task.get("stage") or task.get("pending") or ""
    ).strip()
    bits = [str(task.get("goal") or "").strip()]
    if where:
        bits.append(where[:80])
    if key:
        bits.append(key)
    card = _normalize_card(
        {
            "task_id": task.get("id") or "",
            "kind": task.get("kind") or "",
            "goal": task.get("goal") or "",
            "binding": dict(binding),
            "stage": str(task.get("stage") or ""),
            "metrics": dict(task.get("facts") or {}),
            "one_liner": " · ".join(bit for bit in bits if bit),
            "closed_at": datetime.now(timezone.utc).isoformat(),
            "status": "shelved",
        }
    )
    recent = normalize_recent(state.get("recent"))
    if card:
        recent.append(card)
    state["recent"] = recent[-RECENT_TASK_CARD_LIMIT:]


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
        "stage": str(task.get("stage") or ""),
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
        "stage": str(raw.get("stage") or "").strip(),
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
    "BIND_HANDOFF_FROM",
    "BIND_HANDOFF_REASON",
    "BIND_RESUME_GOAL",
    "BIND_RESUME_KIND",
    "begin_work_handoff",
    "close_task",
    "complete_work_handoff",
    "empty_task",
    "ensure_worker_task",
    "get_recent_cards",
    "get_shelf",
    "get_task",
    "normalize_shelf",
    "park_focus",
    "pending_frame_view",
    "restore_shelf",
    "handoff_active",
    "mark_task_down",
    "migrate_flat_into_task",
    "normalize_recent",
    "normalize_task",
    "open_task",
    "patch_task",
    "recent_projection",
    "sync_after_worker_reply",
    "task_projection",
]

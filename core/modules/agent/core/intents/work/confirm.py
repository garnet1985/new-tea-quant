"""work 计划确认：Task.pending + pending 子分流 → 开干 / 追问 / 改方案。"""

from __future__ import annotations

from typing import Any, Dict, Optional

from core.modules.agent.core.infra.memory.session_store import (
    PENDING_PLAN_CONFIRM,
    PENDING_TAG_PLAN_CONFIRM,
    clear_pending,
    set_pending,
)
from core.modules.agent.core.infra.memory.task_memory import (
    ensure_worker_task,
    get_task,
    patch_task,
)
from core.modules.agent.core.intents.work.pending_nav import (
    INTENT_ABORT,
    INTENT_ASIDE,
    INTENT_CLARIFY,
    INTENT_CONFIRM,
    INTENT_REVISE,
    classify_pending_turn,
)


def _safe_task(session_id: str) -> Dict[str, Any]:
    try:
        return get_task(session_id) or {}
    except ValueError:
        return {}


def inject_confirm_extras(
    extras: Dict[str, Any],
    *,
    session_id: str,
    text: str,
    provider_id: str = "",
    billing: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """根据 Task.pending 与 pending 子分流，写入 ``confirmed`` / ``pending_intent``。

    有 provider 时走 LLM；否则正则弱兜底。票名纠错硬拦，不开干。
    """
    out = dict(extras)
    if out.get("confirmed") is True or out.get("skip_confirm") is True:
        return out
    task = _safe_task(session_id)
    pending = str(task.get("pending") or "").strip()
    if not pending:
        return out
    raw = str(text or "").strip()
    try:
        from core.modules.agent.core.nav.patterns import is_name_correction

        if is_name_correction(raw):
            out["pending_intent"] = INTENT_CLARIFY
            out.setdefault("await_confirm", True)
            return out
    except Exception:
        pass

    digest = str(task.get("working_digest") or "").strip()
    bill = billing if isinstance(billing, dict) else None
    cached = ""
    if bill is not None:
        cached = str(bill.get("_pending_intent") or "").strip().lower()
    if cached in {
        INTENT_CONFIRM,
        INTENT_CLARIFY,
        INTENT_REVISE,
        INTENT_ABORT,
        INTENT_ASIDE,
    }:
        intent = cached  # type: ignore[assignment]
    else:
        intent = classify_pending_turn(
            raw,
            pending=pending,
            digest=digest,
            provider_id=str(provider_id or "").strip(),
            billing=bill,
            session_id=session_id,
        )
        if bill is not None and intent:
            bill["_pending_intent"] = intent
    out["pending_intent"] = intent
    if intent == INTENT_CONFIRM:
        binding = task.get("binding") if isinstance(task.get("binding"), dict) else {}
        out["confirmed"] = True
        out["await_confirm"] = False
        for src, dst in (
            ("strategy_key", "strategy_key"),
            ("tag_key", "tag_key"),
            ("job", "job"),
        ):
            if binding.get(src) and not out.get(dst):
                out[dst] = binding[src]
        return out
    out.setdefault("await_confirm", True)
    if intent == INTENT_ABORT:
        out["pending_abort"] = True
    elif intent == INTENT_REVISE:
        out["pending_revise"] = True
    elif intent == INTENT_CLARIFY:
        out["pending_clarify"] = True
    elif intent == INTENT_ASIDE:
        out["pending_aside"] = True
        out["await_confirm"] = False
    return out


def pin_entry_from_task(session_id: str) -> str:
    """待确认时沿用 binding.work_entry，避免短句「执行」被重新分流。"""
    task = _safe_task(session_id)
    pending = str(task.get("pending") or "").strip()
    if not pending:
        return ""
    binding = task.get("binding") if isinstance(task.get("binding"), dict) else {}
    entry = str(binding.get("work_entry") or "").strip()
    return entry if entry.startswith("work/") else ""


def begin_plan_confirm(
    session_id: str,
    *,
    goal: str,
    work_entry: str,
    pending: str = PENDING_PLAN_CONFIRM,
    kind: str = "strategy.author",
    strategy_key: str = "",
    tag_key: str = "",
    job: str = "",
) -> None:
    try:
        ensure_worker_task(
            session_id,
            goal=goal or work_entry,
            continues=True,
            kind=kind,
        )
        updates: Dict[str, Any] = {"work_entry": work_entry}
        if strategy_key:
            updates["strategy_key"] = strategy_key
        if tag_key:
            updates["tag_key"] = tag_key
        if job:
            updates["job"] = job
        patch_task(session_id, binding_updates=updates)
        set_pending(pending, session_id)
    except ValueError:
        # session_id 非法时仍允许出计划文案；不落盘
        return


def release_pending_plan(session_id: str) -> None:
    """换话题：丢掉还没跑的草稿，计划不再挂着。"""
    from core.modules.agent.core.intents.work.strategy_plan import discard_draft
    from core.modules.agent.core.intents.work.strategy_presence import bound_strategy_key

    try:
        discard_draft(bound_strategy_key(session_id))
        patch_task(session_id, facts_updates={"plan_patch": None})
    except ValueError:
        pass
    finish_plan_confirm(session_id)


def finish_plan_confirm(session_id: str) -> None:
    try:
        clear_pending(session_id)
        patch_task(session_id, status="active", pending="")
    except ValueError:
        return


def strategy_plan_text(goal: str, *, strategy_key: str = "") -> str:
    key_line = f"- 策略 key：`{strategy_key}`\n" if strategy_key else (
        "- 策略 key：确认后请带上，或下轮说明目录名\n"
    )
    g = str(goal or "制定并回测策略").strip()
    # 无模型 stub：把笼统 goal 收成可检验默认准则，避免复读用户问句
    from core.modules.agent.core.intents.work.reply_detect import plan_criterion_ok

    stub_line = g
    probe = f"## 测试计划\n\n一句话：{g}\n\n**请回复「执行」开始。**\n"
    if not plan_criterion_ok(probe, user_text=g):
        stub_line = (
            "相关主题股票中，收盘价站上 20 日均线且当日成交额高于近 20 日均额，"
            "按默认止盈止损做价格回测验证"
        )
    return (
        "## 测试计划\n\n"
        f"一句话：{stub_line}\n\n"
        "就按下面默认跑（有意见再说）：\n"
        f"{key_line}"
        "- 样本：随机约 300 只\n"
        "- 数据：日线；有数据的全部时间\n"
        "- 出场：止损 10%；止盈 10%/20%；最长 30 个开盘日\n"
        "- 本轮：机会盘点 + 价格回测\n\n"
        "**请回复「执行」开始。**\n\n"
        "[下一步]\n"
        "执行\n"
        "样本改成××再测"
    )


def tag_plan_text(goal: str, *, tag_key: str = "") -> str:
    key_line = f"- 标签 key：`{tag_key}`\n" if tag_key else "- 标签 key：确认时请提供\n"
    g = str(goal or "新建特征标签").strip()
    return (
        "## 特征标签计划\n\n"
        f"一句话：{g}\n\n"
        f"{key_line}"
        "- 确认后：create → validate → start\n\n"
        "**请回复「执行」开始。**\n\n"
        "[下一步]\n"
        "执行"
    )


def pending_for_entry(work_entry: str) -> str:
    if work_entry == "work/tag_create":
        return PENDING_TAG_PLAN_CONFIRM
    return PENDING_PLAN_CONFIRM

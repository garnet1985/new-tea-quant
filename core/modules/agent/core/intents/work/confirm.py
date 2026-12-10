"""work 计划确认：Task.pending + 短句「执行」→ 开干。"""

from __future__ import annotations

from typing import Any, Dict

from core.modules.agent.core.intents.work_lanes import (
    is_plan_confirm_utterance,
    is_pending_hold_utterance,
)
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
) -> Dict[str, Any]:
    """根据 Task.pending 与用户话，写入 ``confirmed`` / binding 键。

    仅短确认口令（或极短续句）算确认；长句新意图留给支路重出计划卡。
    """
    out = dict(extras)
    if out.get("confirmed") is True or out.get("skip_confirm") is True:
        return out
    task = _safe_task(session_id)
    pending = str(task.get("pending") or "").strip()
    if not pending:
        return out
    raw = str(text or "").strip()
    if is_pending_hold_utterance(raw):
        out.setdefault("await_confirm", True)
        return out
    # 仅认明确确认口令；禁止「任意 ≤40 字 + pinned」把纠错票名当成执行
    try:
        from core.modules.agent.core.nav.patterns import is_name_correction

        if is_name_correction(raw):
            out.setdefault("await_confirm", True)
            return out
    except Exception:
        pass
    if not is_plan_confirm_utterance(raw):
        return out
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
    return (
        "## 测试计划\n\n"
        f"一句话：{g}\n\n"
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

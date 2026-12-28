"""会话落盘：全文记录、局部任务状态、跨会话偏好。"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from core.infra.project_context import ProjectContext
from core.modules.agent.core.policy.conf import (
    DEFAULT_SESSION_ID,
    PREFERENCE_MAX_CHARS,
    PREFERENCE_MAX_RULES,
    PRODUCT_PROVIDER_ID,
    SESSION_ARCHIVE_AFTER,
    SESSION_KEEP_ACTIVE,
    SESSION_RECENT_TURNS,
)

_SESSION_ID = re.compile(r"^[a-zA-Z0-9_]{1,64}$")


def default_session_id() -> str:
    return DEFAULT_SESSION_ID


def agent_root() -> Path:
    return ProjectContext.path.get_userspace_ntq_directory() / "agent"


def preferences_path() -> Path:
    return agent_root() / "preferences.json"


def settings_path() -> Path:
    """产品侧 Agent 设置：默认 Provider 等（userspace/system/.ntq/agent/settings.json）。"""
    return agent_root() / "settings.json"


def sessions_root() -> Path:
    return agent_root() / "sessions"


def session_directory(session_id: str = DEFAULT_SESSION_ID) -> Path:
    sid = _parse_session_id(session_id)
    path = sessions_root() / sid
    path.mkdir(parents=True, exist_ok=True)
    (path / "archive").mkdir(parents=True, exist_ok=True)
    return path


def load_preferences() -> List[str]:
    path = preferences_path()
    if not path.is_file():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    items = raw.get("rules") if isinstance(raw, dict) else None
    if not isinstance(items, list):
        return []
    out: List[str] = []
    for item in items:
        text = str(item or "").strip()
        if text and text not in out:
            out.append(text)
    return out


def save_preferences(rules: List[str]) -> None:
    path = preferences_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    cleaned: List[str] = []
    for item in rules:
        text = str(item or "").strip()
        if text and text not in cleaned:
            cleaned.append(text)
    path.write_text(
        json.dumps({"rules": cleaned}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def remember_preference(rule: str) -> List[str]:
    text = str(rule or "").strip()
    if len(text) > PREFERENCE_MAX_CHARS:
        text = text[:PREFERENCE_MAX_CHARS].rstrip()
    rules = load_preferences()
    if text and text not in rules:
        if len(rules) >= PREFERENCE_MAX_RULES:
            raise ValueError(f"跨会话偏好最多 {PREFERENCE_MAX_RULES} 条")
        rules.append(text)
        save_preferences(rules)
    return rules


def forget_preference(rule: str) -> List[str]:
    text = str(rule or "").strip()
    rules = [item for item in load_preferences() if item != text]
    save_preferences(rules)
    return rules


def replace_preferences(rules: List[str]) -> List[str]:
    """整表替换偏好（设置页保存用）。超长截断；超出条数截断。"""
    cleaned: List[str] = []
    for item in rules or []:
        text = str(item or "").strip()
        if not text:
            continue
        if len(text) > PREFERENCE_MAX_CHARS:
            text = text[:PREFERENCE_MAX_CHARS].rstrip()
        if text and text not in cleaned:
            cleaned.append(text)
        if len(cleaned) >= PREFERENCE_MAX_RULES:
            break
    save_preferences(cleaned)
    return cleaned


def load_default_provider_id() -> str:
    path = settings_path()
    if not path.is_file():
        return PRODUCT_PROVIDER_ID
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return PRODUCT_PROVIDER_ID
    if not isinstance(raw, dict):
        return PRODUCT_PROVIDER_ID
    pid = str(raw.get("default_provider_id") or "").strip()
    return pid or PRODUCT_PROVIDER_ID


def save_default_provider_id(provider_id: str) -> str:
    pid = str(provider_id or "").strip() or PRODUCT_PROVIDER_ID
    path = settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    existing: Dict[str, Any] = {}
    if path.is_file():
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                existing = dict(loaded)
        except (OSError, json.JSONDecodeError):
            existing = {}
    existing["default_provider_id"] = pid
    path.write_text(
        json.dumps(existing, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return pid


def load_state(session_id: str = DEFAULT_SESSION_ID) -> Dict[str, Any]:
    path = session_directory(session_id) / "state.json"
    if not path.is_file():
        return _empty_state()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return _empty_state()
    if not isinstance(raw, dict):
        return _empty_state()
    from core.modules.agent.core.infra.memory.dialogue_memory import normalize_dialogue
    from core.modules.agent.core.infra.memory.task_memory import (
        migrate_flat_into_task,
        normalize_recent,
        normalize_shelf,
        normalize_task,
    )

    state = _empty_state()
    state["dialogue"] = normalize_dialogue(raw.get("dialogue"))
    task = normalize_task(raw.get("task"))
    if task is None:
        task = migrate_flat_into_task(raw)
    state["task"] = task
    state["shelf"] = normalize_shelf(raw.get("shelf"))
    state["recent"] = normalize_recent(raw.get("recent"))
    return state


def save_state(state: Dict[str, Any], session_id: str = DEFAULT_SESSION_ID) -> None:
    from core.modules.agent.core.infra.memory.dialogue_memory import normalize_dialogue
    from core.modules.agent.core.infra.memory.task_memory import (
        normalize_recent,
        normalize_shelf,
        normalize_task,
    )

    path = session_directory(session_id) / "state.json"
    payload = {
        "task": normalize_task(state.get("task")),
        "shelf": normalize_shelf(state.get("shelf")),
        "recent": normalize_recent(state.get("recent")),
        "dialogue": normalize_dialogue(state.get("dialogue")),
    }
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def append_turn(
    *,
    user: str,
    reply: str,
    channel: str,
    handoff: bool,
    session_id: str = DEFAULT_SESSION_ID,
) -> None:
    directory = session_directory(session_id)
    path = directory / "transcript.jsonl"
    record = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "user": str(user or "").strip(),
        "reply": str(reply or "").strip(),
        "channel": str(channel or "").strip(),
        "handoff": bool(handoff),
    }
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    _maybe_archive(directory)


def recent_turns(
    session_id: str = DEFAULT_SESSION_ID, *, limit: int = SESSION_RECENT_TURNS
) -> List[Dict[str, str]]:
    path = session_directory(session_id) / "transcript.jsonl"
    if not path.is_file():
        return []
    rows: List[Dict[str, Any]] = []
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(item, dict):
                rows.append(item)
    except OSError:
        return []
    out: List[Dict[str, str]] = []
    for item in rows[-max(1, int(limit)) :]:
        user = str(item.get("user") or "").strip()
        reply = str(item.get("reply") or "").strip()
        if user:
            out.append({"role": "user", "content": user})
        if reply:
            out.append({"role": "assistant", "content": reply})
    return out


def context_block(
    session_id: str = DEFAULT_SESSION_ID,
    *,
    lane: str = "narrow",
) -> str:
    """投影组装：Global → 对话态 → Task → Recent；按车道硬顶从后往前砍。"""
    from core.modules.agent.core.infra.context.projection_pack import pack_context_layers

    return str(pack_context_layers(session_id, lane=lane).get("text") or "").strip()


PENDING_PLAN_CONFIRM = "awaiting_plan_confirm"
PENDING_PORTFOLIO_CONFIRM = "awaiting_portfolio_confirm"
PENDING_TAG_PLAN_CONFIRM = "awaiting_tag_plan_confirm"

_EXECUTE_TOOLS_CLEAR_PENDING = frozenset(
    {
        "strategy_ops",
        "tag_ops",
    }
)


def set_pending(pending: str, session_id: str = DEFAULT_SESSION_ID) -> Dict[str, Any]:
    """写入当前 Task 待确认标记（如测试计划确认）。"""
    from core.modules.agent.core.infra.memory.task_memory import patch_task

    patch_task(session_id, pending=str(pending or "").strip())
    return load_state(session_id)


def clear_pending(session_id: str = DEFAULT_SESSION_ID) -> Dict[str, Any]:
    """清空待确认标记。"""
    return set_pending("", session_id)


def redline_type_offered(session_id: str = DEFAULT_SESSION_ID, kind: str = "") -> bool:
    """这一类红线在本会话是否已经引导过。"""
    from core.modules.agent.core.infra.memory.dialogue_memory import (
        KEY_REDLINE_TYPES,
        get_dialogue_memory,
    )

    key = str(kind or "").strip()
    guided = get_dialogue_memory(session_id).get(KEY_REDLINE_TYPES) or []
    return key in guided


def mark_redline_type(session_id: str = DEFAULT_SESSION_ID, kind: str = "") -> Dict[str, Any]:
    from core.modules.agent.core.infra.memory.dialogue_memory import patch_dialogue_memory

    patch_dialogue_memory(session_id, redline_type=str(kind or "").strip())
    return load_state(session_id)


def should_clear_pending_for_tool(tool_name: str) -> bool:
    name = str(tool_name or "").strip()
    if name in _EXECUTE_TOOLS_CLEAR_PENDING:
        return True
    return name.startswith("start_")


def update_state_from_tool(
    result: Dict[str, Any],
    session_id: str = DEFAULT_SESSION_ID,
    *,
    tool_name: str = "",
) -> Dict[str, Any]:
    """用工具摘要刷新当前 Task。不写 Global。"""
    from core.modules.agent.core.infra.memory.task_memory import (
        ensure_worker_task,
        get_task,
        patch_task,
    )

    if not isinstance(result, dict):
        return load_state(session_id)
    if get_task(session_id) is None:
        ensure_worker_task(session_id, goal="")
    binding_updates: Dict[str, Any] = {}
    key = str(result.get("key") or "").strip()
    if key:
        name = str(tool_name or "")
        if (
            name == "tag_ops"
            or name.startswith(("read_tag", "list_tag"))
            or str(result.get("kind") or "") == "tag"
        ):
            binding_updates["tag_key"] = key
        elif (
            name == "data_ext_ops" and str(result.get("resource") or "") == "table"
        ) or name.startswith(("list_data", "describe_data", "check_data")):
            binding_updates["table_key"] = key
        else:
            binding_updates["strategy_key"] = key
    facts_updates: Dict[str, Any] = {}
    for name in (
        "total_return",
        "max_drawdown",
        "win_rate",
        "total_trades",
        "total_opportunities",
        "hit_stocks",
        "date",
        "version_id",
        "group_id",
        "tag_values_count",
        "saved_tag_values",
        "ok_jobs",
        "failed_jobs",
    ):
        if name in result and result.get(name) not in (None, ""):
            facts_updates[name] = result.get(name)
    summary = result.get("summary") if isinstance(result.get("summary"), dict) else {}
    for name, value in summary.items():
        if value not in (None, "") and name in {
            "total_return",
            "max_drawdown",
            "win_rate",
            "total_trades",
            "total_opportunities",
            "trigger_stocks",
            "trigger_ratio",
        }:
            facts_updates[name] = value
    nested = result.get("result") if isinstance(result.get("result"), dict) else {}
    for name in (
        "total_opportunities",
        "hit_stocks",
        "date",
        "at_limit_up_count",
        "universe",
    ):
        if nested.get(name) not in (None, ""):
            facts_updates[name] = nested.get(name)
    pending_clear = "" if should_clear_pending_for_tool(tool_name) else None
    stage_target = _stage_after_tool(tool_name, result)
    patch_task(
        session_id,
        pending=pending_clear,
        stage=stage_target or None,
        binding_updates=binding_updates or None,
        facts_updates=facts_updates or None,
    )
    return load_state(session_id)


def _stage_after_tool(tool_name: str, result: Dict[str, Any]) -> str:
    """策略管线 stage 推进：按工具结果算目标 stage；无事件返回空。"""
    name = str(tool_name or "").strip()
    if not isinstance(result, dict) or not result.get("ok"):
        return ""
    action = str(result.get("action") or "").strip().lower()
    if name == "strategy_ops":
        if action == "create":
            return "created"
        if action in {"write", "patch", "write_rolling"}:
            # 重写后旧 validate/结果作废 → 倒退回 written
            return "written"
        if action in {"validate", "validate_rolling"}:
            return "validated"
        return ""
    if name == "start_strategy_job":
        return "running"
    if name == "read_report":
        status = str(result.get("status") or "").strip().lower()
        if status in {"running", "pending", "queued"}:
            return ""
        return "reported"
    return ""


def clear_task_memory(
    session_id: str = DEFAULT_SESSION_ID,
    *,
    clear_recent: bool = False,
) -> Dict[str, Any]:
    """清空当前 Task（可选一并清空 Recent 卡）。保留 Global / 对话态 / transcript。"""
    state = load_state(session_id)
    state["task"] = None
    state["shelf"] = []
    if clear_recent:
        state["recent"] = []
    save_state(state, session_id)
    return state


def clear_session(session_id: str = DEFAULT_SESSION_ID) -> None:
    """清空会话对话与局部状态。不碰跨会话偏好和策略产物。"""
    directory = session_directory(session_id)
    transcript = directory / "transcript.jsonl"
    if transcript.is_file():
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        archive = directory / "archive" / f"transcript-{stamp}.jsonl"
        transcript.replace(archive)
    summary = directory / "compact_summary.md"
    if summary.is_file():
        try:
            summary.unlink()
        except OSError:
            pass
    save_state(_empty_state(), session_id)


def _empty_state() -> Dict[str, Any]:
    from core.modules.agent.core.infra.memory.dialogue_memory import empty_dialogue

    return {
        "task": None,
        "shelf": [],
        "recent": [],
        "dialogue": empty_dialogue(),
    }


def _parse_session_id(session_id: str) -> str:
    sid = str(session_id or "").strip() or DEFAULT_SESSION_ID
    if not _SESSION_ID.fullmatch(sid):
        raise ValueError("session_id 无效")
    return sid


def _maybe_archive(directory: Path) -> None:
    path = directory / "transcript.jsonl"
    if not path.is_file():
        return
    try:
        lines = [
            line
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
    except OSError:
        return
    if len(lines) <= SESSION_ARCHIVE_AFTER:
        return
    keep = lines[-SESSION_KEEP_ACTIVE:]
    old = lines[:-SESSION_KEEP_ACTIVE]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    archive = directory / "archive" / f"transcript-{stamp}.jsonl"
    try:
        with archive.open("a", encoding="utf-8") as handle:
            for line in old:
                handle.write(line + "\n")
        path.write_text("\n".join(keep) + "\n", encoding="utf-8")
    except OSError:
        return


__all__ = [
    "append_turn",
    "PENDING_PLAN_CONFIRM",
    "PENDING_PORTFOLIO_CONFIRM",
    "PENDING_TAG_PLAN_CONFIRM",
    "redline_type_offered",
    "clear_pending",
    "clear_session",
    "clear_task_memory",
    "context_block",
    "default_session_id",
    "forget_preference",
    "load_default_provider_id",
    "load_preferences",
    "load_state",
    "mark_redline_type",
    "recent_turns",
    "remember_preference",
    "replace_preferences",
    "save_default_provider_id",
    "save_preferences",
    "save_state",
    "session_directory",
    "set_pending",
    "settings_path",
    "should_clear_pending_for_tool",
    "update_state_from_tool",
]

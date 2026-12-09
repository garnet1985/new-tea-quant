"""记忆门卫（M-cost）：够用→业务轮；不够用→管控轮再业务。

本机状态可很大；硬顶是每轮投影进模型的量。管控轮只做 compact/归档，不干活。
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from core.modules.agent_legacy.core.code.conf.conf import (
    ARCHIVE_COMPACT_MAX_BYTES,
    ARCHIVE_COMPACT_MAX_FILES,
    COMPACT_CHAR_THRESHOLD,
    COMPACT_MSG_THRESHOLD,
    COMPACT_SUMMARY_MAX_CHARS,
    DEFAULT_SESSION_ID,
    PROJECTION_CHAR_SOFT_LIMIT,
    SESSION_VERBATIM_TURNS,
)
from core.modules.agent_legacy.core.code.context.context_pack import (
    build_session_memory,
    load_compact_summary,
    load_transcript_rows,
    maybe_llm_compact,
    save_compact_summary,
    should_llm_compact,
)
from core.modules.agent_legacy.core.code.memory.session_store import (
    context_block,
    session_directory,
)

logger = logging.getLogger(__name__)

BRANCH_BUSINESS = "business"
BRANCH_CONTROL = "control"


def estimate_projection_chars(
    session_id: str = DEFAULT_SESSION_ID,
    *,
    lane: str = "narrow",
) -> int:
    """估算本轮结构化投影 + 会话记忆字符（非精确 token）。门卫默认按窄车道。"""
    from core.modules.agent_legacy.core.code.context.projection_pack import (
        pack_context_layers,
        session_memory_verbatim_for_lane,
    )

    packed = pack_context_layers(session_id, lane=lane)
    v = session_memory_verbatim_for_lane(lane)
    mem = build_session_memory(session_id, verbatim_turns=v)
    total = int(packed.get("used_chars") or 0)
    for item in mem:
        total += len(str(item.get("content") or ""))
    return total


def decide_branch(session_id: str = DEFAULT_SESSION_ID) -> str:
    """够用→business；不够用→control。按窄车道估（最紧）。"""
    if should_llm_compact(session_id):
        return BRANCH_CONTROL
    chars = estimate_projection_chars(session_id, lane="narrow")
    soft = max(1000, int(PROJECTION_CHAR_SOFT_LIMIT))
    hard = max(soft, int(COMPACT_CHAR_THRESHOLD))
    if chars >= soft:
        return BRANCH_CONTROL
    rows = load_transcript_rows(session_id)
    if len(rows) >= max(1, int(COMPACT_MSG_THRESHOLD)):
        return BRANCH_CONTROL
    if chars >= hard:
        return BRANCH_CONTROL
    return BRANCH_BUSINESS


def prepare_turn_memory(
    session_id: str = DEFAULT_SESSION_ID,
    *,
    provider_id: str,
    billing: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """回合入口门卫：不够用则先管控（compact），再由调用方组业务 messages。"""
    branch = decide_branch(session_id)
    out: Dict[str, Any] = {
        "branch": branch,
        "compacted": False,
        "projection_chars": estimate_projection_chars(session_id, lane="narrow"),
        "method": "",
        "lane": "narrow",
    }
    if branch == BRANCH_BUSINESS:
        return out

    # —— 管控轮 ——
    ok = maybe_llm_compact(
        session_id, provider_id=provider_id, billing=billing
    )
    method = "llm" if ok else ""
    if not ok:
        ok = extractive_compact(session_id)
        method = "extractive" if ok else ""
    if ok:
        _sync_summary_to_task(session_id)
        _archive_compact_snapshot(session_id)
        out["compacted"] = True
        out["method"] = method
        out["projection_chars"] = estimate_projection_chars(
            session_id, lane="narrow"
        )
        logger.info(
            "memory gate control: session=%s method=%s chars≈%s",
            session_id,
            method,
            out["projection_chars"],
        )
    else:
        logger.warning("memory gate control failed: session=%s", session_id)
    return out


def extractive_compact(session_id: str = DEFAULT_SESSION_ID) -> bool:
    """无模型时的抽取式摘要落盘（仍算管控成功）。"""
    from core.modules.agent_legacy.core.code.context.context_pack import extractive_digest

    rows = load_transcript_rows(session_id)
    if not rows:
        return False
    v = max(0, int(SESSION_VERBATIM_TURNS))
    older = rows[:-v] if v else rows
    digest = extractive_digest(older)
    block = context_block(session_id)
    parts = []
    if block:
        parts.append("状态：\n" + block)
    if digest:
        parts.append("更早对话：\n" + digest)
    text = "\n\n".join(parts).strip()
    if not text:
        return False
    if len(text) > COMPACT_SUMMARY_MAX_CHARS:
        text = text[:COMPACT_SUMMARY_MAX_CHARS].rstrip() + "…"
    save_compact_summary(session_id, text)
    return True


def _sync_summary_to_task(session_id: str) -> None:
    summary = load_compact_summary(session_id)
    if not summary:
        return
    from core.modules.agent_legacy.core.code.memory.task_memory import get_task, patch_task

    if get_task(session_id) is None:
        return
    patch_task(session_id, working_digest=summary)


def _archive_compact_snapshot(session_id: str) -> None:
    """摘要副本进 sessions/<id>/archive/；超配额删最旧。"""
    summary = load_compact_summary(session_id)
    if not summary:
        return
    directory = session_directory(session_id)
    archive = directory / "archive"
    try:
        archive.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        path = archive / f"compact-{stamp}.md"
        path.write_text(summary + "\n", encoding="utf-8")
    except OSError:
        logger.exception("archive compact write failed")
        return
    _prune_compact_archives(archive)


def _prune_compact_archives(archive_dir: Any) -> None:
    try:
        files = sorted(
            archive_dir.glob("compact-*.md"),
            key=lambda p: p.stat().st_mtime,
        )
    except OSError:
        return
    max_n = max(1, int(ARCHIVE_COMPACT_MAX_FILES))
    while len(files) > max_n:
        old = files.pop(0)
        try:
            old.unlink()
        except OSError:
            break
    budget = max(10_000, int(ARCHIVE_COMPACT_MAX_BYTES))
    total = 0
    try:
        total = sum(f.stat().st_size for f in files)
    except OSError:
        return
    while files and total > budget:
        old = files.pop(0)
        try:
            total -= old.stat().st_size
            old.unlink()
        except OSError:
            break


__all__ = [
    "BRANCH_BUSINESS",
    "BRANCH_CONTROL",
    "decide_branch",
    "estimate_projection_chars",
    "extractive_compact",
    "prepare_turn_memory",
]

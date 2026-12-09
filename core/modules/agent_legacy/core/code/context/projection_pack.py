"""投影分层预算：按车道硬顶，从后往前砍（保 Global + Task 核心）。

窄/宽预算来自 ``conf.MODEL_CONTEXT_WINDOW_TOKENS`` × fraction（SSOT，非每轮探测）。
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from core.modules.agent_legacy.core.code.conf.conf import (
    DEFAULT_SESSION_ID,
    PROJECTION_BUDGET_NARROW_CHARS,
    PROJECTION_BUDGET_WIDE_CHARS,
    PROJECTION_LAYER_DIALOGUE_MAX,
    PROJECTION_LAYER_GLOBAL_MAX,
    PROJECTION_LAYER_RECENT_MAX,
    PROJECTION_LAYER_TASK_MAX,
    SESSION_VERBATIM_TURNS,
)

LANE_NARROW = "narrow"  # guide / present / 默认（≈ glm 128K 侧）
LANE_WIDE = "wide"  # worker（≈ flash 1M 侧，仍用产品软顶）


def lane_budget_chars(lane: str) -> int:
    key = str(lane or "").strip().lower()
    if key == LANE_WIDE:
        return max(4000, int(PROJECTION_BUDGET_WIDE_CHARS))
    return max(2000, int(PROJECTION_BUDGET_NARROW_CHARS))


def pack_context_layers(
    session_id: str = DEFAULT_SESSION_ID,
    *,
    lane: str = LANE_NARROW,
) -> Dict[str, Any]:
    """组装并裁切分层投影；返回 text + 可观测字段。"""
    from core.modules.agent_legacy.core.code.memory.dialogue_memory import dialogue_projection
    from core.modules.agent_legacy.core.code.memory.global_memory import global_projection
    from core.modules.agent_legacy.core.code.memory.task_memory import (
        recent_projection,
        task_projection,
    )

    layers: List[Tuple[str, str]] = [
        ("global", _clip(global_projection(), PROJECTION_LAYER_GLOBAL_MAX)),
        ("dialogue", _clip(dialogue_projection(session_id), PROJECTION_LAYER_DIALOGUE_MAX)),
        ("task", _clip(task_projection(session_id), PROJECTION_LAYER_TASK_MAX)),
        ("recent", _clip(recent_projection(session_id), PROJECTION_LAYER_RECENT_MAX)),
    ]
    budget = lane_budget_chars(lane)
    kept: List[Tuple[str, str]] = []
    dropped: List[str] = []
    used = 0
    # 从前往后保留；超预算时从后往前丢（先丢 recent）
    for name, text in layers:
        body = str(text or "").strip()
        if not body:
            continue
        kept.append((name, body))
        used += len(body) + (2 if used else 0)

    while kept and used > budget:
        name, body = kept.pop()  # drop last
        dropped.append(name)
        used = sum(len(b) for _, b in kept) + max(0, len(kept) - 1) * 2

    # 若仍超（单层过大）：再截最后一层
    while kept and used > budget:
        name, body = kept[-1]
        allow = budget - (used - len(body))
        if allow < 80:
            dropped.append(name)
            kept.pop()
            used = sum(len(b) for _, b in kept) + max(0, len(kept) - 1) * 2
            continue
        kept[-1] = (name, body[:allow].rstrip() + "…")
        used = sum(len(b) for _, b in kept) + max(0, len(kept) - 1) * 2
        break

    text = "\n\n".join(b for _, b in kept).strip()
    return {
        "text": text,
        "lane": LANE_WIDE if str(lane).strip().lower() == LANE_WIDE else LANE_NARROW,
        "budget_chars": budget,
        "used_chars": len(text),
        "layers_kept": [n for n, _ in kept],
        "layers_dropped": dropped,
    }


def session_memory_verbatim_for_lane(lane: str) -> int:
    """宽车道可多留近原文；窄车道只留更少。"""
    if str(lane).strip().lower() == LANE_WIDE:
        return max(0, int(SESSION_VERBATIM_TURNS))
    return max(0, min(2, int(SESSION_VERBATIM_TURNS)))


def _clip(text: str, limit: int) -> str:
    body = str(text or "").strip()
    lim = max(40, int(limit))
    if len(body) <= lim:
        return body
    return body[: lim - 1].rstrip() + "…"


__all__ = [
    "LANE_NARROW",
    "LANE_WIDE",
    "lane_budget_chars",
    "pack_context_layers",
    "session_memory_verbatim_for_lane",
]

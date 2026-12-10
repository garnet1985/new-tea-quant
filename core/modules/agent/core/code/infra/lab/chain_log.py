"""开发者 chain trace 落盘：``lab/chains.jsonl``。

开关：``NTQ_AGENT_DEBUG=1`` 或 ``NTQ_AGENT_LAB=1`` 或 lab/enabled 哨兵。
schema 与内存 ``TraceLog.to_dict()`` 一致，远端网站可直接复用字段。
"""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Mapping, Optional

from core.modules.agent.constants import DEBUG_ENV
from core.modules.agent.core.code.infra.lab.run_log import lab_dir, lab_enabled

_TRUTHY = frozenset({"1", "true", "yes", "on"})


def chains_path() -> Path:
    return lab_dir() / "chains.jsonl"


def debug_enabled() -> bool:
    """显式 debug，或与 lab 共用开关。"""
    raw = os.environ.get(DEBUG_ENV, "").strip().lower()
    if raw in _TRUTHY:
        return True
    return lab_enabled()


def maybe_append_chain_trace(
    trace: Optional[Mapping[str, Any]],
    *,
    tag: str = "",
) -> Optional[str]:
    """开关关 / 空 trace → None；写盘失败吞掉。成功返回 log id。"""
    if not debug_enabled():
        return None
    if not isinstance(trace, Mapping):
        return None
    chains = trace.get("chains")
    if not isinstance(chains, list) or not chains:
        return None
    try:
        return _append(trace, tag=tag)
    except Exception:
        return None


def _append(trace: Mapping[str, Any], *, tag: str) -> str:
    log_id = str(uuid.uuid4())
    entry: Dict[str, Any] = {
        "id": log_id,
        "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "input": str(trace.get("input") or ""),
        "session_id": str(trace.get("session_id") or ""),
        "task_id": str(trace.get("task_id") or ""),
        "intent": str(trace.get("intent") or ""),
        "chains": list(trace.get("chains") or []),
        "ms_total": _float(trace.get("ms_total")),
        "catfood_total": _float(trace.get("catfood_total")),
    }
    tag_s = str(tag or "").strip()
    if tag_s:
        entry["tag"] = tag_s

    path = chains_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return log_id


def finish_and_log(
    *,
    tag: str = "",
    billing: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """snapshot 当前 ContextVar trace → 可选写入 billing → 落盘。"""
    from core.modules.agent.core.code.infra.loop.trace import snapshot_trace

    snap = snapshot_trace()
    if not snap:
        return None
    if isinstance(billing, dict):
        billing["_chain_trace"] = snap
    maybe_append_chain_trace(snap, tag=tag)
    return snap


def _float(value: Any) -> float:
    try:
        return round(max(0.0, float(value or 0)), 4)
    except (TypeError, ValueError):
        return 0.0

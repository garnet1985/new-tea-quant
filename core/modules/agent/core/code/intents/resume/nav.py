"""nav/resume — 读 short.next，跳过 visited。"""

from __future__ import annotations

from typing import Any, Dict


def route(short: Dict[str, Any], *, text: str = "") -> str:
    """选出下一条 chain / 子节点。待实现。"""
    nxt = str((short or {}).get("next") or "").strip()
    if nxt:
        return nxt
    raise NotImplementedError("resume：无 short.next，待实现诚实收束")

"""visit 计数 + 指纹防环。见 CONCEPTS、DEC-15。

键（同 bubble / short.visit_counts）：
- nav 决策：``nav:<nav_id>→<next>``
- chain：``chain:<chain_id>`` 或 ``chain:<chain_id>#<input_fp>``
- 工具：``tool:<name>#<args_fp>``
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, Mapping, MutableMapping, Optional, Tuple

from core.modules.agent.core.code.infra.loop.types import DEFAULT_REPEAT_MAX


def fingerprint(payload: Any) -> str:
    """稳定短指纹；换输入 → 新键，允许再跑。"""
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]


def nav_visit_key(nav_id: str, next_id: str) -> str:
    return f"nav:{nav_id}→{next_id}"


def chain_visit_key(chain_id: str, input_fp: Optional[str] = None) -> str:
    if input_fp:
        return f"chain:{chain_id}#{input_fp}"
    return f"chain:{chain_id}"


def tool_visit_key(tool_name: str, args_fp: str) -> str:
    return f"tool:{tool_name}#{args_fp}"


def _counts(short: Mapping[str, Any]) -> Dict[str, int]:
    raw = short.get("visit_counts")
    if not isinstance(raw, dict):
        return {}
    out: Dict[str, int] = {}
    for k, v in raw.items():
        try:
            out[str(k)] = int(v)
        except (TypeError, ValueError):
            continue
    return out


def visit_count(short: Mapping[str, Any], key: str) -> int:
    return _counts(short).get(key, 0)


def can_visit(
    short: Mapping[str, Any],
    key: str,
    *,
    repeat_max: int = DEFAULT_REPEAT_MAX,
) -> Tuple[bool, str]:
    """进入前检查；已达上限则拒。"""
    cap = max(1, int(repeat_max))
    n = visit_count(short, key)
    if n >= cap:
        return False, f"visit 超限 key={key} count={n} max={cap}"
    return True, ""


def record_visit(
    short: Mapping[str, Any],
    key: str,
) -> Dict[str, Any]:
    """返回应合并进 short_patch 的 visit_counts 增量（整表替换式）。"""
    counts = _counts(short)
    counts[key] = counts.get(key, 0) + 1
    return {"visit_counts": counts}


def check_and_record(
    short: MutableMapping[str, Any] | Mapping[str, Any],
    key: str,
    *,
    repeat_max: int = DEFAULT_REPEAT_MAX,
) -> Tuple[bool, str, Dict[str, Any]]:
    """原子：可进则给出 patch；不可进则 empty patch。"""
    ok, reason = can_visit(short, key, repeat_max=repeat_max)
    if not ok:
        return False, reason, {}
    return True, "", record_visit(short, key)

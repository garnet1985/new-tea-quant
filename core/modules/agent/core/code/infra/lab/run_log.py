"""Agent Lab：隐蔽开关下的本机 runs.jsonl（对照猫粮 / route，不进产品）。"""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence

from core.modules.agent.constants import LAB_ENV

_TRUTHY = frozenset({"1", "true", "yes", "on"})
_REPLY_PREVIEW = 200


def lab_dir() -> Path:
    from core.infra.project_context import ProjectContext

    return ProjectContext.path.get_agent_extensions_directory() / "lab"


def runs_path() -> Path:
    return lab_dir() / "runs.jsonl"


def lab_enabled() -> bool:
    """``NTQ_AGENT_LAB=1`` 或 ``userspace/system/agent/lab/enabled`` 哨兵。"""
    raw = os.environ.get(LAB_ENV, "").strip().lower()
    if raw in _TRUTHY:
        return True
    try:
        return (lab_dir() / "enabled").is_file()
    except Exception:
        return False


def maybe_append_lab_run(
    *,
    question: str,
    session_id: str = "",
    billing: Optional[Mapping[str, Any]] = None,
    result: Optional[Mapping[str, Any]] = None,
    ok: bool = True,
    error: str = "",
    tag: str = "",
) -> Optional[str]:
    """开关关则立刻返回；写盘失败吞掉。成功返回 run id。"""
    if not lab_enabled():
        return None
    try:
        return _append_lab_run(
            question=question,
            session_id=session_id,
            billing=billing,
            result=result,
            ok=ok,
            error=error,
            tag=tag,
        )
    except Exception:
        return None


def _append_lab_run(
    *,
    question: str,
    session_id: str,
    billing: Optional[Mapping[str, Any]],
    result: Optional[Mapping[str, Any]],
    ok: bool,
    error: str,
    tag: str,
) -> str:
    from core.modules.agent.core.code.executor.shared.llm_trace import (
        summarize_llm_trace,
    )

    bill = billing if isinstance(billing, Mapping) else {}
    out = result if isinstance(result, Mapping) else {}
    trace = out.get("llm_trace")
    if not isinstance(trace, Mapping):
        trace = summarize_llm_trace(bill)
    reply = str(out.get("reply") or "")
    run_id = str(uuid.uuid4())
    route = bill.get("_route") if isinstance(bill.get("_route"), Mapping) else None
    if route is None and isinstance(trace.get("route"), Mapping):
        route = dict(trace["route"])
    flags = bill.get("_route_flags")
    if not isinstance(flags, Mapping):
        flags = trace.get("route_flags") if isinstance(trace.get("route_flags"), Mapping) else {}

    entry: Dict[str, Any] = {
        "id": run_id,
        "ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "ok": bool(ok),
        "session_id": str(session_id or ""),
        "question": str(question or ""),
        "handoff": bool(out.get("handoff")),
        "mode": str(out.get("mode") or ("work" if out.get("handoff") else "ask")),
        "catfood_spent": _float(out.get("catfood_spent"), bill.get("catfood_spent")),
        "route": dict(route) if isinstance(route, Mapping) else {},
        "route_flags": dict(flags) if isinstance(flags, Mapping) else {},
        "llm_trace": _slim_trace(trace),
        "reply_chars": len(reply),
        "reply_preview": reply[:_REPLY_PREVIEW],
    }
    # 若本轮有 Step chain trace（debug/lab），一并写入 runs 便于对照
    chain_trace = bill.get("_chain_trace")
    if isinstance(chain_trace, Mapping) and isinstance(chain_trace.get("chains"), list):
        entry["chains"] = list(chain_trace.get("chains") or [])
        entry["chains_intent"] = str(chain_trace.get("intent") or "")
        entry["chains_ms_total"] = _float(chain_trace.get("ms_total"))

    if error:
        entry["error"] = str(error)[:500]
    tag_s = str(tag or "").strip()
    if tag_s:
        entry["tag"] = tag_s

    path = runs_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return run_id


def list_recent(n: int = 20) -> List[Dict[str, Any]]:
    """最近 n 条（旧→新）；文件不存在则空。"""
    path = runs_path()
    if not path.is_file():
        return []
    rows: List[Dict[str, Any]] = []
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    if n <= 0:
        return rows
    return rows[-n:]


def find_run(spec: str) -> Optional[Dict[str, Any]]:
    """按 id 前缀、tag、或负索引（-1 最近）查找。"""
    key = str(spec or "").strip()
    if not key:
        return None
    rows = list_recent(0)
    if not rows:
        return None
    if key.lstrip("-").isdigit() and (key.startswith("-") or key.isdigit()):
        idx = int(key)
        if idx < 0:
            pos = len(rows) + idx
        else:
            pos = idx
        if 0 <= pos < len(rows):
            return rows[pos]
        return None
    for row in reversed(rows):
        rid = str(row.get("id") or "")
        if rid == key or rid.startswith(key):
            return row
        if str(row.get("tag") or "") == key:
            return row
    return None


def tag_run(spec: str, tag: str) -> Optional[Dict[str, Any]]:
    """给已有一条打 tag（重写整文件末尾匹配行）。"""
    label = str(tag or "").strip()
    if not label:
        return None
    target = find_run(spec)
    if target is None:
        return None
    rid = str(target.get("id") or "")
    path = runs_path()
    if not path.is_file() or not rid:
        return None
    lines = path.read_text(encoding="utf-8").splitlines()
    out_lines: List[str] = []
    updated: Optional[Dict[str, Any]] = None
    for line in lines:
        raw = line.strip()
        if not raw:
            continue
        try:
            row = json.loads(raw)
        except json.JSONDecodeError:
            out_lines.append(line)
            continue
        if isinstance(row, dict) and str(row.get("id") or "") == rid:
            row["tag"] = label
            updated = row
            out_lines.append(json.dumps(row, ensure_ascii=False))
        else:
            out_lines.append(json.dumps(row, ensure_ascii=False) if isinstance(row, dict) else line)
    if updated is None:
        return None
    path.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
    return updated


def compare_runs(a_spec: str, b_spec: str) -> Dict[str, Any]:
    left = find_run(a_spec)
    right = find_run(b_spec)
    if left is None or right is None:
        return {
            "ok": False,
            "error": "找不到对照条目（用 id 前缀、tag 或 -1/-2）",
            "a": a_spec,
            "b": b_spec,
        }
    return {
        "ok": True,
        "a": _compare_side(left),
        "b": _compare_side(right),
        "delta": _delta(left, right),
    }


def format_compare(report: Mapping[str, Any]) -> str:
    if not report.get("ok"):
        return f"lab compare: {report.get('error') or 'failed'}"
    a = report.get("a") if isinstance(report.get("a"), Mapping) else {}
    b = report.get("b") if isinstance(report.get("b"), Mapping) else {}
    d = report.get("delta") if isinstance(report.get("delta"), Mapping) else {}
    lines = [
        f"A: {a.get('id')} tag={a.get('tag') or '-'} asks={a.get('ask_count')} "
        f"chars={a.get('prompt_chars')} catfood={a.get('catfood')} route={a.get('route')}",
        f"B: {b.get('id')} tag={b.get('tag') or '-'} asks={b.get('ask_count')} "
        f"chars={b.get('prompt_chars')} catfood={b.get('catfood')} route={b.get('route')}",
        f"Δ asks={d.get('ask_count')} prompt_chars={d.get('prompt_chars')} "
        f"catfood={d.get('catfood')}",
    ]
    return "\n".join(lines)


def format_tail(rows: Sequence[Mapping[str, Any]]) -> str:
    if not rows:
        return "lab: (empty)"
    lines = []
    for i, row in enumerate(rows):
        idx = i - len(rows)
        trace = row.get("llm_trace") if isinstance(row.get("llm_trace"), Mapping) else {}
        route = row.get("route") if isinstance(row.get("route"), Mapping) else {}
        q = str(row.get("question") or "").replace("\n", " ")
        if len(q) > 48:
            q = q[:45] + "..."
        lines.append(
            f"{idx} id={str(row.get('id') or '')[:8]} tag={row.get('tag') or '-'} "
            f"ok={row.get('ok')} asks={trace.get('ask_count')} "
            f"chars={trace.get('prompt_chars')} catfood={row.get('catfood_spent')} "
            f"route={route.get('kind') or '?'}←{route.get('source') or '?'} | {q}"
        )
    return "\n".join(lines)


def _slim_trace(trace: Mapping[str, Any] | None) -> Dict[str, Any]:
    if not isinstance(trace, Mapping):
        return {}
    out: Dict[str, Any] = {
        "ask_count": int(trace.get("ask_count") or 0),
        "prompt_chars": int(trace.get("prompt_chars") or 0),
        "reply_chars": int(trace.get("reply_chars") or 0),
    }
    if "total_tokens" in trace:
        out["total_tokens"] = int(trace.get("total_tokens") or 0)
    if "catfood_preview_sum" in trace:
        out["catfood_preview_sum"] = _float(trace.get("catfood_preview_sum"))
    if "catfood_settled" in trace:
        out["catfood_settled"] = _float(trace.get("catfood_settled"))
    by = trace.get("by_intent")
    if isinstance(by, Mapping):
        slim_by: Dict[str, Any] = {}
        for name, bucket in by.items():
            if not isinstance(bucket, Mapping):
                continue
            slim_by[str(name)] = {
                "count": int(bucket.get("count") or 0),
                "prompt_chars": int(bucket.get("prompt_chars") or 0),
                "catfood_preview": _float(bucket.get("catfood_preview")),
            }
        out["by_intent"] = slim_by
    return out


def _compare_side(row: Mapping[str, Any]) -> Dict[str, Any]:
    trace = row.get("llm_trace") if isinstance(row.get("llm_trace"), Mapping) else {}
    route = row.get("route") if isinstance(row.get("route"), Mapping) else {}
    return {
        "id": str(row.get("id") or "")[:8],
        "tag": str(row.get("tag") or ""),
        "question": str(row.get("question") or "")[:80],
        "ask_count": int(trace.get("ask_count") or 0),
        "prompt_chars": int(trace.get("prompt_chars") or 0),
        "catfood": _float(row.get("catfood_spent"), trace.get("catfood_settled")),
        "route": f"{route.get('kind') or '?'}←{route.get('source') or '?'}",
        "by_intent": trace.get("by_intent") if isinstance(trace.get("by_intent"), Mapping) else {},
    }


def _delta(a: Mapping[str, Any], b: Mapping[str, Any]) -> Dict[str, Any]:
    sa = _compare_side(a)
    sb = _compare_side(b)
    return {
        "ask_count": int(sb["ask_count"]) - int(sa["ask_count"]),
        "prompt_chars": int(sb["prompt_chars"]) - int(sa["prompt_chars"]),
        "catfood": round(float(sb["catfood"]) - float(sa["catfood"]), 4),
    }


def _float(*values: Any) -> float:
    for value in values:
        if value is None:
            continue
        try:
            return round(max(0.0, float(value)), 4)
        except (TypeError, ValueError):
            continue
    return 0.0

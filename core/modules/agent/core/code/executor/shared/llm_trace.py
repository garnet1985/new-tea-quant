"""本轮每次接触大模型的花费轨迹（C0 电表）。

记：phase / intent / 上下文字符 / usage token / 本步猫粮预览。
结算总额仍以 settle 为准；分项用于定位浪费，不替代会员流水。
"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence


def message_chars(messages: Sequence[Mapping[str, Any]] | None) -> int:
    total = 0
    for row in messages or ():
        if not isinstance(row, Mapping):
            continue
        content = row.get("content")
        if content is None:
            continue
        if isinstance(content, str):
            total += len(content)
        else:
            total += len(str(content))
    return total


def _usage_ints(usage: Mapping[str, Any] | None) -> Dict[str, int]:
    if not isinstance(usage, Mapping):
        return {}
    out: Dict[str, int] = {}
    for src, dst in (
        ("prompt_tokens", "prompt_tokens"),
        ("completion_tokens", "completion_tokens"),
        ("total_tokens", "total_tokens"),
        ("input_tokens", "prompt_tokens"),
        ("output_tokens", "completion_tokens"),
    ):
        raw = usage.get(src)
        if raw is None:
            continue
        try:
            out[dst] = max(0, int(raw))
        except (TypeError, ValueError):
            continue
    if "total_tokens" not in out:
        pt = out.get("prompt_tokens")
        ct = out.get("completion_tokens")
        if pt is not None or ct is not None:
            out["total_tokens"] = int(pt or 0) + int(ct or 0)
    return out


def _float_or_none(value: Any) -> Optional[float]:
    if value is None:
        return None
    try:
        return round(max(0.0, float(value)), 4)
    except (TypeError, ValueError):
        return None


def note_llm_step(
    billing: Optional[Dict[str, Any]],
    *,
    phase: str,
    intent: str = "",
    messages: Sequence[Mapping[str, Any]] | None = None,
    reply: str = "",
    usage: Mapping[str, Any] | None = None,
    ntq: Mapping[str, Any] | None = None,
    model: str = "",
    provider_id: str = "",
) -> None:
    """往 billing.ask_log 追加一步；维护 ask_count。"""
    if billing is None:
        return
    prompt_chars = message_chars(messages)
    reply_text = str(reply or "")
    reply_chars = len(reply_text)
    usage_ints = _usage_ints(usage)
    step_catfood = None
    if isinstance(ntq, Mapping):
        step_catfood = _float_or_none(ntq.get("catfood_spent"))

    entry: Dict[str, Any] = {
        "i": int(billing.get("ask_count") or 0) + 1,
        "phase": str(phase or "local"),
        "intent": str(intent or ""),
        "prompt_chars": prompt_chars,
        "reply_chars": reply_chars,
        "message_count": len(list(messages or ())),
    }
    if model:
        entry["model"] = str(model)
    if provider_id:
        entry["provider_id"] = str(provider_id)
    if usage_ints:
        entry["usage"] = usage_ints
    if step_catfood is not None:
        entry["catfood_preview"] = step_catfood

    billing["ask_count"] = int(entry["i"])
    log = billing.get("ask_log")
    if not isinstance(log, list):
        log = []
        billing["ask_log"] = log
    log.append(entry)

    # 开发者 chain trace：费用挂到当前 Step 帧
    try:
        from core.modules.agent.core.code.infra.loop.trace import (
            note_llm_on_current_frame,
        )

        note_llm_on_current_frame(
            catfood=float(step_catfood or 0),
            usage=usage_ints or None,
            prompt_chars=prompt_chars,
            reply_chars=reply_chars,
        )
    except Exception:
        pass


def summarize_llm_trace(billing: Mapping[str, Any] | None) -> Dict[str, Any]:
    """从 ask_log 汇总：按 intent 聚合 + 逐步列表。"""
    if not isinstance(billing, Mapping):
        return {"ask_count": 0, "steps": [], "by_intent": {}}
    log = billing.get("ask_log")
    steps: List[Dict[str, Any]] = list(log) if isinstance(log, list) else []
    by_intent: Dict[str, Dict[str, Any]] = {}
    prompt_chars = 0
    reply_chars = 0
    prompt_tokens = 0
    completion_tokens = 0
    total_tokens = 0
    catfood_preview_sum = 0.0
    has_usage = False
    has_catfood = False

    for raw in steps:
        if not isinstance(raw, Mapping):
            continue
        intent = str(raw.get("intent") or raw.get("phase") or "unknown")
        bucket = by_intent.setdefault(
            intent,
            {
                "count": 0,
                "prompt_chars": 0,
                "reply_chars": 0,
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "catfood_preview": 0.0,
            },
        )
        bucket["count"] += 1
        pc = int(raw.get("prompt_chars") or 0)
        rc = int(raw.get("reply_chars") or 0)
        bucket["prompt_chars"] += pc
        bucket["reply_chars"] += rc
        prompt_chars += pc
        reply_chars += rc
        usage = raw.get("usage") if isinstance(raw.get("usage"), Mapping) else {}
        if usage:
            has_usage = True
            pt = int(usage.get("prompt_tokens") or 0)
            ct = int(usage.get("completion_tokens") or 0)
            tt = int(usage.get("total_tokens") or (pt + ct))
            bucket["prompt_tokens"] += pt
            bucket["completion_tokens"] += ct
            bucket["total_tokens"] += tt
            prompt_tokens += pt
            completion_tokens += ct
            total_tokens += tt
        cf = raw.get("catfood_preview")
        if cf is not None:
            has_catfood = True
            try:
                v = max(0.0, float(cf))
            except (TypeError, ValueError):
                v = 0.0
            bucket["catfood_preview"] = round(float(bucket["catfood_preview"]) + v, 4)
            catfood_preview_sum += v

    for bucket in by_intent.values():
        bucket["catfood_preview"] = round(float(bucket["catfood_preview"]), 4)

    out: Dict[str, Any] = {
        "ask_count": int(billing.get("ask_count") or len(steps)),
        "prompt_chars": prompt_chars,
        "reply_chars": reply_chars,
        "by_intent": by_intent,
        "steps": steps,
    }
    if has_usage:
        out["prompt_tokens"] = prompt_tokens
        out["completion_tokens"] = completion_tokens
        out["total_tokens"] = total_tokens
    if has_catfood:
        out["catfood_preview_sum"] = round(catfood_preview_sum, 4)
    settled = billing.get("catfood_spent")
    if settled is not None:
        try:
            out["catfood_settled"] = round(max(0.0, float(settled)), 2)
        except (TypeError, ValueError):
            pass
    route = billing.get("_route")
    if isinstance(route, Mapping) and route:
        out["route"] = dict(route)
    flags = billing.get("_route_flags")
    if isinstance(flags, Mapping) and flags:
        out["route_flags"] = dict(flags)
    return out


def note_route_flag(
    billing: Optional[Dict[str, Any]],
    flag: str,
    *,
    value: Any = True,
) -> None:
    """C5：错分流/confirm 空转等标记（写入 llm_trace.route_flags）。"""
    if billing is None:
        return
    key = str(flag or "").strip()
    if not key:
        return
    flags = billing.get("_route_flags")
    if not isinstance(flags, dict):
        flags = {}
        billing["_route_flags"] = flags
    flags[key] = value
    route = billing.get("_route")
    if isinstance(route, dict):
        route_flags = route.get("flags")
        if not isinstance(route_flags, dict):
            route_flags = {}
            route["flags"] = route_flags
        route_flags[key] = value


def format_llm_trace(trace: Mapping[str, Any] | None) -> str:
    """给人看的一行摘要（harness / 日志）。"""
    if not isinstance(trace, Mapping) or (
        not trace.get("steps") and not trace.get("route")
    ):
        return "llm_trace: (empty)"
    parts = [
        f"asks={trace.get('ask_count')}",
        f"prompt_chars={trace.get('prompt_chars')}",
        f"reply_chars={trace.get('reply_chars')}",
    ]
    if "total_tokens" in trace:
        parts.append(f"tokens={trace.get('total_tokens')}")
    if "catfood_preview_sum" in trace:
        parts.append(f"catfood_preview={trace.get('catfood_preview_sum')}")
    if "catfood_settled" in trace:
        parts.append(f"settled={trace.get('catfood_settled')}")
    route = trace.get("route") if isinstance(trace.get("route"), Mapping) else {}
    if route:
        kind = route.get("kind") or "?"
        source = route.get("source") or "?"
        parts.append(f"route={kind}←{source}")
    flags = trace.get("route_flags")
    if isinstance(flags, Mapping) and flags:
        parts.append(
            "flags=" + ",".join(sorted(str(k) for k in flags if flags.get(k)))
        )
    by = trace.get("by_intent") if isinstance(trace.get("by_intent"), Mapping) else {}
    intent_bits = []
    for name, bucket in by.items():
        if not isinstance(bucket, Mapping):
            continue
        intent_bits.append(f"{name}×{bucket.get('count')}")
    if intent_bits:
        parts.append("[" + ", ".join(intent_bits) + "]")
    return "llm_trace: " + " ".join(parts)

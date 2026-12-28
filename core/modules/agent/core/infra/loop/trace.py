"""Chain / nav 逐步 trace：开发者 debug + 远端可复用同一 schema。

- 内存：``TraceLog``（ContextVar，一轮对话一份）
- 落盘：lab/debug 开时写 ``lab/chains.jsonl``（见 ``infra/lab/chain_log``）
- ``id`` 一律用 Step.id；猫粮/token 由 LLM 步回填到「当前帧」
- 防环凭据：每帧带 ``visit_key`` / ``fp`` / ``visit_n`` / ``repeat_max``（DEC-15）
"""

from __future__ import annotations

import time
from contextvars import ContextVar, Token
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Mapping, Optional, Sequence

from core.modules.agent.core.infra.loop.types import (
    DEFAULT_REPEAT_MAX,
    StepResult,
)
from core.modules.agent.core.infra.loop.visits import (
    chain_visit_key,
    check_and_record,
    fingerprint,
    nav_visit_key,
    visit_count,
)

_trace_log: ContextVar[Optional["TraceLog"]] = ContextVar(
    "ntq_agent_trace_log", default=None
)
_current_frame_i: ContextVar[int] = ContextVar("ntq_agent_trace_frame_i", default=-1)


@dataclass
class TraceFrame:
    """一步的可读记录（与 Step.id 对齐）。"""

    id: str
    kind: str = "chain"  # nav | chain
    status: str = ""
    summary: str = ""
    next: Optional[str] = None
    call_intent: Optional[str] = None
    return_to: Optional[str] = None
    handoff_intent: Optional[str] = None
    tools: List[str] = field(default_factory=list)
    # 防环凭据（与 short.visit_counts 同键）
    visit_key: str = ""
    fp: str = ""  # input / 决策指纹
    visit_n: int = 0  # 记入后的次数
    repeat_max: int = DEFAULT_REPEAT_MAX
    visit_ok: bool = True
    visit_reason: str = ""
    catfood: float = 0.0
    tokens: Dict[str, int] = field(default_factory=dict)
    prompt_chars: int = 0
    reply_chars: int = 0
    ms: float = 0.0
    miss: bool = False

    def to_dict(self) -> Dict[str, Any]:
        raw = asdict(self)
        for key in ("next", "call_intent", "return_to", "handoff_intent", "visit_reason"):
            if not raw.get(key):
                raw.pop(key, None)
        if not raw.get("tools"):
            raw.pop("tools", None)
        if not raw.get("tokens"):
            raw.pop("tokens", None)
        if not raw.get("catfood"):
            raw.pop("catfood", None)
        if not raw.get("prompt_chars"):
            raw.pop("prompt_chars", None)
        if not raw.get("reply_chars"):
            raw.pop("reply_chars", None)
        if not raw.get("miss"):
            raw.pop("miss", None)
        if raw.get("ms") == 0:
            raw.pop("ms", None)
        if not raw.get("visit_key"):
            raw.pop("visit_key", None)
            raw.pop("fp", None)
            raw.pop("visit_n", None)
            raw.pop("repeat_max", None)
            raw.pop("visit_ok", None)
        elif raw.get("visit_ok", True):
            raw.pop("visit_ok", None)
        return raw


@dataclass
class TraceLog:
    """一轮 user input 的调用链。"""

    input: str
    session_id: str = ""
    task_id: str = ""
    intent: str = ""
    chains: List[TraceFrame] = field(default_factory=list)
    visit_counts: Dict[str, int] = field(default_factory=dict)
    started_ms: float = field(default_factory=lambda: time.time() * 1000)

    def append(self, frame: TraceFrame) -> int:
        self.chains.append(frame)
        return len(self.chains) - 1

    def current(self) -> Optional[TraceFrame]:
        i = _current_frame_i.get()
        if 0 <= i < len(self.chains):
            return self.chains[i]
        if self.chains:
            return self.chains[-1]
        return None

    def to_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "input": self.input,
            "session_id": self.session_id,
            "task_id": self.task_id,
            "intent": self.intent,
            "chains": [f.to_dict() for f in self.chains],
            "ms_total": round(sum(f.ms for f in self.chains), 2),
            "catfood_total": round(sum(f.catfood for f in self.chains), 4),
        }
        if self.visit_counts:
            out["visit_counts"] = dict(self.visit_counts)
        return out


def begin_trace(
    user_text: str,
    *,
    session_id: str = "",
    task_id: str = "",
    intent: str = "",
) -> TraceLog:
    """开启本轮 trace。

    若同 context 已有缓冲（runner 已开），**不覆盖**，以免嵌套 intent
    冲掉 nav/root 帧；仅在缺 intent 时补标。
    """
    existing = _trace_log.get()
    if existing is not None:
        if intent and not existing.intent:
            existing.intent = str(intent)
        return existing
    log = TraceLog(
        input=str(user_text or ""),
        session_id=str(session_id or ""),
        task_id=str(task_id or ""),
        intent=str(intent or ""),
    )
    _trace_log.set(log)
    _current_frame_i.set(-1)
    return log


def get_trace() -> Optional[TraceLog]:
    return _trace_log.get()


def reset_trace(token: Optional[Token] = None) -> None:
    if token is not None:
        _trace_log.reset(token)
    else:
        _trace_log.set(None)
    _current_frame_i.set(-1)


def set_trace_intent(intent: str) -> None:
    log = get_trace()
    if log is not None and intent:
        log.intent = str(intent)


def _input_fp(ctx: Any, short: Mapping[str, Any]) -> str:
    """同 bubble 内区分「同一 chain 不同输入」。"""
    payload = {
        "text": str(getattr(ctx, "user_text", "") or ""),
        "branch": short.get("explain_branch") or short.get("work_branch"),
        "sub": short.get("work_sub"),
        "entry": short.get("work_entry"),
        "return_to": short.get("return_to"),
    }
    return fingerprint(payload)


def _visit_creds(
    step: Any,
    result: StepResult,
    ctx: Any,
) -> Dict[str, Any]:
    step_id = str(getattr(step, "id", "") or "")
    kind = str(getattr(step, "kind", "") or "chain")
    repeat_max = int(getattr(step, "repeat_max", DEFAULT_REPEAT_MAX) or DEFAULT_REPEAT_MAX)
    short: Dict[str, Any] = dict(getattr(ctx, "short", None) or {})
    short.update(result.short_patch or {})

    if kind == "nav":
        next_id = str(
            result.next
            or result.handoff_intent
            or (f"call:{result.call_intent}" if result.call_intent else "")
            or ""
        )
        fp = fingerprint({"nav": step_id, "next": next_id, "text": getattr(ctx, "user_text", "")})
        key = nav_visit_key(step_id, next_id or "_")
    else:
        fp = _input_fp(ctx, short)
        key = chain_visit_key(step_id, fp)

    ok, reason, patch = check_and_record(short, key, repeat_max=repeat_max)
    if patch:
        if not isinstance(result.short_patch, dict):
            result.short_patch = {}
        result.short_patch.update(patch)
        short.update(patch)

    n = visit_count(short, key)
    log = get_trace()
    if log is not None and isinstance(short.get("visit_counts"), dict):
        log.visit_counts = {
            str(k): int(v) for k, v in short["visit_counts"].items()
        }

    return {
        "visit_key": key,
        "fp": fp,
        "visit_n": n,
        "repeat_max": repeat_max,
        "visit_ok": ok,
        "visit_reason": reason,
        "short": short,
    }


def frame_from_result(
    step_id: str,
    *,
    kind: str,
    result: StepResult,
    ms: float = 0.0,
    tools: Optional[Sequence[str]] = None,
    visit_key: str = "",
    fp: str = "",
    visit_n: int = 0,
    repeat_max: int = DEFAULT_REPEAT_MAX,
    visit_ok: bool = True,
    visit_reason: str = "",
) -> TraceFrame:
    tool_names: List[str] = []
    if tools:
        tool_names = [str(t) for t in tools if str(t).strip()]
    elif result.tools_seen:
        for row in result.tools_seen:
            if isinstance(row, Mapping):
                name = str(row.get("tool") or row.get("name") or "").strip()
            else:
                name = str(row).strip()
            if name:
                tool_names.append(name)
    return TraceFrame(
        id=str(step_id),
        kind=str(kind or "chain"),
        status=str(result.status or ""),
        summary=str(result.summary or ""),
        next=result.next,
        call_intent=result.call_intent,
        return_to=result.return_to,
        handoff_intent=result.handoff_intent,
        tools=tool_names,
        visit_key=visit_key,
        fp=fp,
        visit_n=int(visit_n or 0),
        repeat_max=int(repeat_max or DEFAULT_REPEAT_MAX),
        visit_ok=bool(visit_ok),
        visit_reason=str(visit_reason or ""),
        ms=round(float(ms or 0), 2),
        miss=bool(result.miss),
    )


def record_step(
    step_id: str,
    *,
    kind: str,
    result: StepResult,
    ms: float = 0.0,
    tools: Optional[Sequence[str]] = None,
    visit_key: str = "",
    fp: str = "",
    visit_n: int = 0,
    repeat_max: int = DEFAULT_REPEAT_MAX,
    visit_ok: bool = True,
    visit_reason: str = "",
) -> Optional[int]:
    """往当前 TraceLog 追加一帧；无缓冲则忽略。"""
    log = get_trace()
    if log is None:
        return None
    idx = log.append(
        frame_from_result(
            step_id,
            kind=kind,
            result=result,
            ms=ms,
            tools=tools,
            visit_key=visit_key,
            fp=fp,
            visit_n=visit_n,
            repeat_max=repeat_max,
            visit_ok=visit_ok,
            visit_reason=visit_reason,
        )
    )
    _current_frame_i.set(idx)
    intent = ""
    if isinstance(result.short_patch, dict):
        intent = str(result.short_patch.get("intent") or "")
    if intent and not log.intent:
        log.intent = intent
    return idx


def record_step_obj(
    step: Any,
    result: StepResult,
    *,
    ms: float = 0.0,
    visit: Optional[Mapping[str, Any]] = None,
) -> Optional[int]:
    """从 Step 实例取 id/kind 再记录。"""
    step_id = str(getattr(step, "id", "") or "")
    kind = str(getattr(step, "kind", "") or "chain")
    v = dict(visit or {})
    return record_step(
        step_id,
        kind=kind,
        result=result,
        ms=ms,
        visit_key=str(v.get("visit_key") or ""),
        fp=str(v.get("fp") or ""),
        visit_n=int(v.get("visit_n") or 0),
        repeat_max=int(v.get("repeat_max") or DEFAULT_REPEAT_MAX),
        visit_ok=bool(v.get("visit_ok", True)),
        visit_reason=str(v.get("visit_reason") or ""),
    )


def note_llm_on_current_frame(
    *,
    catfood: float = 0.0,
    usage: Optional[Mapping[str, Any]] = None,
    prompt_chars: int = 0,
    reply_chars: int = 0,
) -> None:
    """LLM 完成后把费用记到当前帧（complete → note_llm_step 钩子）。"""
    log = get_trace()
    if log is None:
        return
    frame = log.current()
    if frame is None:
        return
    if catfood:
        frame.catfood = round(float(frame.catfood) + float(catfood), 4)
    if prompt_chars:
        frame.prompt_chars = int(frame.prompt_chars) + int(prompt_chars)
    if reply_chars:
        frame.reply_chars = int(frame.reply_chars) + int(reply_chars)
    if isinstance(usage, Mapping):
        tokens = dict(frame.tokens)
        for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
            raw = usage.get(key)
            if raw is None:
                continue
            try:
                tokens[key] = int(tokens.get(key) or 0) + max(0, int(raw))
            except (TypeError, ValueError):
                continue
        frame.tokens = tokens


def snapshot_trace() -> Optional[Dict[str, Any]]:
    log = get_trace()
    return None if log is None else log.to_dict()


def run_traced(step: Any, ctx: Any) -> StepResult:
    """执行一步：记 visit 指纹 → 超限则收束 → 写入 trace。"""
    t0 = time.perf_counter()
    out = step.run(ctx)
    ms = (time.perf_counter() - t0) * 1000.0
    creds = _visit_creds(step, out, ctx)
    if not creds["visit_ok"]:
        reason = str(creds["visit_reason"] or "visit 超限")
        patch = dict(out.short_patch or {})
        patch["visit_blocked"] = True
        patch["visit_key"] = creds["visit_key"]
        out = StepResult(
            status="done",
            output=str(out.output or "") or f"已停止重复步骤：{reason}",
            summary=f"{getattr(step, 'id', '?')} blocked: {reason}",
            short_patch=patch,
            miss=True,
        )
        # 同步 ctx.short，供同轮后续 hop 看见计数
        if hasattr(ctx, "short") and isinstance(ctx.short, dict):
            ctx.short.update(patch)
    else:
        if hasattr(ctx, "short") and isinstance(ctx.short, dict):
            vc = (out.short_patch or {}).get("visit_counts")
            if isinstance(vc, dict):
                ctx.short["visit_counts"] = vc
    record_step_obj(step, out, ms=ms, visit=creds)
    return out

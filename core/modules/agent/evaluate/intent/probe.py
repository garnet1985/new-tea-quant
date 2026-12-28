"""一级探针：跑 PROBE_CASES（边界 / 陷阱 / 待确认）。

    python -m core.modules.agent.evaluate.intent.probe --mode regex
    python -m core.modules.agent.evaluate.intent.probe --mode ask --provider ntq
    python -m core.modules.agent.evaluate.intent.probe --batch trap --mode ask
"""

from __future__ import annotations

import argparse
import sys
import uuid
from typing import Any, Dict, List, Optional, Sequence

from core.modules.agent.core.nav.router import route
from core.modules.agent.evaluate.intent.level1 import PROBE_CASES, expected_kinds

def _seed_pending(session_id: str) -> bool:
    """挂 awaiting_plan_confirm；当前树没有任务记忆 API 时返回 False（用例跳过）。"""
    try:
        from core.modules.agent.core.infra.memory.session_store import (
            PENDING_PLAN_CONFIRM,
            set_pending,
        )
        from core.modules.agent.core.infra.memory.task_memory import open_task
    except ImportError:
        return False
    open_task(session_id, kind="strategy.ideate", goal="intent_gold_set pending")
    set_pending(PENDING_PLAN_CONFIRM, session_id)
    return True


def _clear_session(session_id: str) -> None:
    try:
        from core.modules.agent.core.infra.memory.session_store import clear_session

        clear_session(session_id)
    except Exception:
        pass


def _seed_shelf(session_id: str) -> bool:
    """待确认搁到架子上，栈顶空着。"""
    if not _seed_pending(session_id):
        return False
    from core.modules.agent.core.infra.memory.task_memory import park_focus

    return park_focus(session_id) is not None


def probe_one(
    text: str,
    *,
    mode: str,
    provider_id: str,
    session_id: str = "",
    need_pending: bool = False,
    need_shelf: bool = False,
) -> Dict[str, Any]:
    sid = str(session_id or "").strip()
    if need_pending or need_shelf:
        if not sid:
            sid = f"intent_probe_{uuid.uuid4().hex[:10]}"
        seeded = _seed_shelf(sid) if need_shelf else _seed_pending(sid)
        if not seeded:
            return {"skipped": True, "reason": "任务记忆 API 不可用"}
    billing: Dict[str, Any] = {}
    decision = route(
        text,
        provider_id=provider_id,
        mode=mode,
        billing=billing,
        session_id=sid or None,
    )
    meta = billing.get("_route") if isinstance(billing.get("_route"), dict) else {}
    frames: Dict[str, Any] = {"top": None, "shelf": []}
    if sid:
        try:
            from core.modules.agent.core.infra.memory.task_memory import (
                pending_frame_view,
            )

            frames = pending_frame_view(sid)
        except Exception:
            frames = {"top": None, "shelf": []}
    return {
        "kind": str(decision.kind or ""),
        "queue": list(decision.queue or (decision.kind,)),
        "flags": list(decision.flags or ()),
        "source": str(meta.get("source") or mode),
        "session_id": sid,
        "frames": frames,
        "ask_count": int(billing.get("ask_count") or 0),
    }


def _mark(kind_hit: bool, queue_hit: bool) -> str:
    if kind_hit and queue_hit:
        return "OK"
    if kind_hit:
        return "~"
    return "X"


def run_suite(
    *,
    mode: str,
    provider_id: str,
    batch: str = "",
    ids: Optional[Sequence[str]] = None,
) -> int:
    want_batch = str(batch or "").strip()
    want_ids = {str(x).strip() for x in (ids or []) if str(x).strip()}
    rows = [
        c
        for c in PROBE_CASES
        if (not want_batch or c["batch"] == want_batch)
        and (not want_ids or c["id"] in want_ids)
    ]
    if not rows:
        print("无匹配用例", file=sys.stderr)
        return 2

    per_batch: Dict[str, List[int]] = {}
    ok_kind = ok_queue = skipped = 0
    lines: List[str] = []
    for case in rows:
        modes = case.get("modes")
        if isinstance(modes, list) and modes and mode not in modes:
            skipped += 1
            lines.append(f"SKIP {case['id']} [{case['batch']}] {case['text']}（本模式不跑）")
            continue
        need = bool(case.get("need_pending"))
        sid = ""
        got: Dict[str, Any] = {}
        try:
            got = probe_one(
                case["text"],
                mode=mode,
                provider_id=provider_id,
                need_pending=need,
                need_shelf=bool(case.get("need_shelf")),
            )
            sid = str(got.get("session_id") or "")
        finally:
            if sid:
                _clear_session(sid)

        if got.get("skipped"):
            skipped += 1
            lines.append(f"SKIP {case['id']} [{case['batch']}] {case['text']}（{got.get('reason')}）")
            continue

        exp_q = expected_kinds(case)
        kind_hit = str(got.get("kind") or "") == case["kind"]
        queue_hit = list(got.get("queue") or []) == exp_q
        want_flags = [str(flag) for flag in (case.get("flags") or [])]
        if want_flags and any(flag not in (got.get("flags") or []) for flag in want_flags):
            kind_hit = False
        frame_spec = case.get("frame") if isinstance(case.get("frame"), dict) else {}
        frames = got.get("frames") if isinstance(got.get("frames"), dict) else {}
        if "top" in frame_spec and bool(frames.get("top")) != bool(frame_spec["top"]):
            kind_hit = False
        if "shelf" in frame_spec and bool(frames.get("shelf")) != bool(frame_spec["shelf"]):
            kind_hit = False
        if kind_hit:
            ok_kind += 1
        if queue_hit:
            ok_queue += 1
        stat = per_batch.setdefault(case["batch"], [0, 0])
        stat[0] += 1
        if kind_hit and queue_hit:
            stat[1] += 1

        lines.append(
            f"{_mark(kind_hit, queue_hit)} {case['id']} [{case['batch']}]\n"
            f"  Q: {case['text']}\n"
            f"  动机: {case.get('motive') or ''}\n"
            f"  期望: {case['kind']} queue={exp_q}"
            f"{' (need_pending)' if need else ''}\n"
            f"  实际: {got.get('kind')} queue={list(got.get('queue') or [])} "
            f"source={got.get('source')} flags={','.join(got.get('flags') or ()) or '-'}\n"
            f"  注: {case['note']}"
        )

    print("\n\n".join(lines))
    n = len(rows) - skipped
    print("\n--- 分组合计（kind+queue 全对）---")
    for name in sorted(per_batch):
        total, ok = per_batch[name]
        print(f"  {name:<10} {ok}/{total}")
    print(
        f"\n--- summary mode={mode} provider={provider_id} n={n} "
        f"kind_hit={ok_kind}/{n} queue_hit={ok_queue}/{n}"
        + (f" skipped={skipped}" if skipped else "")
        + " ---"
    )
    print("说明: 只测总门出口。知识命中见 evaluate/knowledge。")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m core.modules.agent.evaluate.intent.probe",
        description="意图判断用例集：边界 / 陷阱 / 多问 / 待确认 / 听不懂",
    )
    parser.add_argument(
        "--mode",
        choices=("regex", "ask"),
        default="regex",
        help="regex=弱兜底（无网可跑）；ask=语意 classifier（需 Provider）",
    )
    parser.add_argument("--provider", default="ntq", help="ask 模式 Provider id")
    parser.add_argument(
        "--batch", default="", help="只跑某组：boundary/trap/multi/pending/unknown"
    )
    parser.add_argument("--id", action="append", default=[], help="只跑指定 id，可重复")
    parser.add_argument("--list", action="store_true", help="只列用例，不跑分流")
    args = parser.parse_args(argv)

    if args.list:
        for case in PROBE_CASES:
            pend = " pending" if case.get("need_pending") else ""
            print(
                f"{case['id']} [{case['batch']}]{pend}  {case['kind']:<8}  {case['text']}"
            )
        return 0

    return run_suite(
        mode=args.mode,
        provider_id=str(args.provider or "ntq"),
        batch=str(args.batch or ""),
        ids=list(args.id or []),
    )


if __name__ == "__main__":
    raise SystemExit(main())

"""Nav 链路探针：只打印「意图 → action 队列」，不跑执行器、不评回复内容。

用法::

    # 正则弱兜底（无网、可重复）
    python -m core.modules.agent_legacy.evaluate.nav_probe --mode regex

    # 语意分流（需可用 Provider）
    python -m core.modules.agent_legacy.evaluate.nav_probe --mode ask --provider ntq

    # 单句
    python -m core.modules.agent_legacy.evaluate.nav_probe --text "执行" --mode ask --pending

    # 只看某批
    python -m core.modules.agent_legacy.evaluate.nav_probe --batch go_now --mode regex
"""

from __future__ import annotations

import argparse
import sys
import uuid
from typing import Any, Dict, List, Optional, Sequence

from core.modules.agent_legacy.core.code.nav.router import Route, route
from core.modules.agent_legacy.evaluate.dialogues.nav import (
    CASES as NAV_PROBE_CASES,
    NavProbeCase,
    expected_queue,
)


def _seed_pending(session_id: str) -> None:
    from core.modules.agent_legacy.core.code.memory.session_store import (
        PENDING_PLAN_CONFIRM,
        set_pending,
    )
    from core.modules.agent_legacy.core.code.memory.task_memory import open_task

    open_task(session_id, kind="strategy.ideate", goal="nav_probe pending")
    set_pending(PENDING_PLAN_CONFIRM, session_id)


def _clear_session(session_id: str) -> None:
    try:
        from core.modules.agent_legacy.core.code.memory.session_store import clear_session

        clear_session(session_id)
    except Exception:
        pass


def probe_one(
    text: str,
    *,
    mode: str,
    provider_id: str,
    session_id: str = "",
    need_pending: bool = False,
) -> Dict[str, Any]:
    sid = str(session_id or "").strip()
    if need_pending:
        if not sid:
            sid = f"nav_probe_{uuid.uuid4().hex[:10]}"
        _seed_pending(sid)
    billing: Dict[str, Any] = {}
    decision = route(
        text,
        provider_id=provider_id,
        mode=mode,
        billing=billing,
        session_id=sid or None,
    )
    route_meta = billing.get("_route") if isinstance(billing.get("_route"), dict) else {}
    return {
        "kind": str(decision.kind or ""),
        "queue": list(decision.queue or (decision.kind,)),
        "continues": [
            bool(getattr(p, "continues", False)) for p in (decision.plan or ())
        ],
        "flags": list(decision.flags or ()),
        "source": str(route_meta.get("source") or mode),
        "session_id": sid,
        "route": decision,
    }


def _queue_ok(got: Sequence[str], expected: Sequence[str]) -> bool:
    return list(got) == list(expected)


def _kind_ok(got_kind: str, expected_action: str) -> bool:
    return str(got_kind or "") == str(expected_action or "")


def format_row(case: NavProbeCase, got: Dict[str, Any]) -> str:
    exp_q = expected_queue(case)
    got_q = got["queue"]
    kind_hit = _kind_ok(got["kind"], case["action"])
    queue_hit = _queue_ok(got_q, exp_q)
    mark = "OK" if kind_hit and queue_hit else ("~" if kind_hit else "X")
    cont = got.get("continues") or []
    cont_s = ",".join("1" if c else "0" for c in cont) if cont else "-"
    flags = ",".join(got.get("flags") or ()) or "-"
    return (
        f"{mark} {case['id']} [{case['batch']}]\n"
        f"  Q: {case['text']}\n"
        f"  意图: {case['intent']}\n"
        f"  期望: {case['action']}  queue={exp_q}\n"
        f"  实际: {got['kind']}  queue={got_q}  continues=[{cont_s}]  "
        f"source={got.get('source')}  flags={flags}\n"
        f"  注: {case['note']}"
    )


def run_suite(
    *,
    mode: str,
    provider_id: str,
    batch: str = "",
    ids: Optional[Sequence[str]] = None,
) -> int:
    want_batch = str(batch or "").strip()
    want_ids = {str(x).strip() for x in (ids or ()) if str(x).strip()}
    rows: List[NavProbeCase] = []
    for case in NAV_PROBE_CASES:
        if want_batch and case["batch"] != want_batch:
            continue
        if want_ids and case["id"] not in want_ids:
            continue
        rows.append(case)
    if not rows:
        print("无匹配用例", file=sys.stderr)
        return 2

    ok_kind = 0
    ok_queue = 0
    lines: List[str] = []
    for case in rows:
        sid = ""
        need = bool(case.get("need_pending"))
        if need:
            sid = f"nav_probe_{case['id'].lower()}"
            _clear_session(sid)
        try:
            got = probe_one(
                case["text"],
                mode=mode,
                provider_id=provider_id,
                session_id=sid,
                need_pending=need,
            )
        finally:
            if sid:
                _clear_session(sid)
        if _kind_ok(got["kind"], case["action"]):
            ok_kind += 1
        if _queue_ok(got["queue"], expected_queue(case)):
            ok_queue += 1
        lines.append(format_row(case, got))

    print("\n\n".join(lines))
    n = len(rows)
    print(
        f"\n--- summary mode={mode} provider={provider_id} n={n} "
        f"kind_hit={ok_kind}/{n} queue_hit={ok_queue}/{n} ---"
    )
    print(
        "说明: 只测 Nav 出口（意图→action）。内容与 work lane 下一阶段再测。"
        " need_pending 用例会临时挂 awaiting_plan_confirm。"
    )
    # regex 弱兜底允许若干失败；语意路径期望更高，但不在此 hard-fail CI
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m core.modules.agent_legacy.evaluate.nav_probe",
        description="Nav 链路探针：意图 + action（不管回复内容）",
    )
    parser.add_argument(
        "--mode",
        choices=("regex", "ask"),
        default="regex",
        help="regex=弱兜底；ask=语意 classifier（需 Provider）",
    )
    parser.add_argument(
        "--provider",
        default="ntq",
        help="ask 模式 Provider id（默认 ntq）",
    )
    parser.add_argument("--batch", default="", help="只跑某 batch，如 go_now / work")
    parser.add_argument(
        "--id",
        action="append",
        default=[],
        help="只跑指定 id，可重复，如 --id N17 --id N18",
    )
    parser.add_argument("--text", default="", help="单句探针（不走 30 条集）")
    parser.add_argument(
        "--pending",
        action="store_true",
        help="单句时挂 awaiting_plan_confirm 再分流",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="只列出 30 条，不跑分流",
    )
    args = parser.parse_args(argv)

    if args.list:
        for case in NAV_PROBE_CASES:
            pend = " pending" if case.get("need_pending") else ""
            print(
                f"{case['id']} [{case['batch']}]{pend}  "
                f"{case['action']:<8}  {case['text']}"
            )
        return 0

    if str(args.text or "").strip():
        sid = f"nav_probe_one_{uuid.uuid4().hex[:8]}" if args.pending else ""
        if sid:
            _clear_session(sid)
        try:
            got = probe_one(
                str(args.text).strip(),
                mode=args.mode,
                provider_id=str(args.provider or "ntq"),
                session_id=sid,
                need_pending=bool(args.pending),
            )
        finally:
            if sid:
                _clear_session(sid)
        print(f"Q: {args.text.strip()}")
        print(f"action: {got['kind']}")
        print(f"queue:  {got['queue']}")
        print(f"continues: {got['continues']}")
        print(f"source: {got['source']}")
        print(f"flags:  {got['flags']}")
        return 0

    return run_suite(
        mode=args.mode,
        provider_id=str(args.provider or "ntq"),
        batch=str(args.batch or ""),
        ids=list(args.id or []),
    )


if __name__ == "__main__":
    raise SystemExit(main())

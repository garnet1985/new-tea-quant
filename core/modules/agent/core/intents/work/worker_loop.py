"""work LLM 工具环：写策略 / 跑回测 / 打标等。

自 legacy ``executor/worker/pipeline`` 迁入；计划确认卡识别走 ``reply_detect``。
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Sequence

from core.modules.agent.contracts import AgentError
from core.modules.agent.core.policy.conf import (
    PRODUCT_PROVIDER_ID,
    WORKER_MAX_TOKENS,
    WORKER_NO_PROGRESS_LIMIT,
    WORKER_OWN_EXTRA_BODY,
    WORKER_OWN_EXTRA_PROVIDER_ID,
    WORKER_PROBE_STREAK_LIMIT,
    WORKER_REPEAT_TOOL_LIMIT,
    WORKER_REPEAT_TOOL_NAME_LIMIT,
    WORKER_TIMEOUT_SECONDS,
    WORKER_TRIED_BOARD_MAX_ITEMS,
)
from core.modules.agent.core.infra.llm.complete import ask
from core.modules.agent.core.infra.llm.decision import decision, usable_reply
from core.modules.agent.core.infra.llm.json_safe import dumps_json
from core.modules.agent.core.infra.present.present import record_tool_seen
from core.modules.agent.core.infra.llm.prompt_loader import load_nudge
from core.modules.agent.core.infra.llm.use_tool import use_tool
from core.modules.agent.core.intents.work.system_prompt import worker_system_prompt
from core.modules.agent.core.nav import patterns as nav_patterns
from core.modules.agent.core.infra.context.context_pack import (
    build_tried_board,
    clip_tool_result_content,
    compact_working_messages,
    strip_tried_board,
)
from core.modules.agent.core.tools.general.fs_read_cache import (
    clear_fs_read_cache,
    normalize_userspace_rel,
)
from core.modules.agent.core.infra.memory.session_store import (
    PENDING_PLAN_CONFIRM,
    PENDING_PORTFOLIO_CONFIRM,
    PENDING_TAG_PLAN_CONFIRM,
    set_pending,
    update_state_from_tool,
)
from core.modules.agent.core.intents.work.pending_nav import (
    INTENT_CLARIFY,
    INTENT_CONFIRM,
    INTENT_REVISE,
    classify_pending_turn,
)
from core.modules.agent.core.intents.work_lanes import (
    ideate_clarify_nudge,
    ideate_plan_nudge,
    is_go_now,
    resolve_allowlist,
)
from core.modules.agent.core.intents.work.reply_detect import (
    asks_user_permission,
    extract_plan_one_liner,
    is_deferred_plan_reply,
    is_next_step_offer,
    is_portfolio_plan_confirm,
    is_tag_plan_confirm,
    is_test_plan_confirm,
    is_zero_opportunity_report,
    plan_criterion_ok,
)
from core.modules.agent.core.tools.tool_catalog import ToolCatalog


def run(
    catalog: ToolCatalog,
    text: str,
    *,
    memory: List[Dict[str, str]],
    max_steps: int,
    session_id: str,
    provider_id: str,
    billing: Optional[Dict[str, Any]] = None,
    allowed_tool_names: Optional[Sequence[str]] = None,
    work_lane: str = "",
    work_kind: str = "",
    pending_intent: str = "",
    fresh_ideate: bool = False,
) -> Dict[str, Any]:
    """返回 ``{reply, tools_seen}``，供 present 解析 scenario。

    ``allowed_tool_names`` 非空时只暴露并执行白名单内工具（work lane 闸）。
    ``work_kind=ideate`` 时强制先出计划确认单。
    ``pending_intent``：上游 pending 子分流结果，有则不再二次 classify。
    ``fresh_ideate``：本轮刚挂 pending、首出计划卡——跳过 pending 分流，避免把定案话当确认。
    """
    clear_fs_read_cache()
    allow: Optional[set[str]] = None
    if allowed_tool_names is not None:
        allow = {str(n).strip() for n in allowed_tool_names if str(n).strip()}
    messages: List[Dict[str, str]] = [
        {
            "role": "system",
            "content": worker_system_prompt(
                catalog,
                allowed_tool_names=allow,
                work_lane=work_lane,
                work_kind=work_kind,
            ),
        },
        *memory,
        {"role": "user", "content": text},
    ]
    kind_key = str(work_kind or "").strip()
    ideate = kind_key == "ideate"
    ideate_nudged = False
    # 改准则 / 修错 / 开干：start_* 强制 ignore_cache（pending 默认开干不靠口令正则）
    _pending = ""
    _digest = ""
    try:
        from core.modules.agent.core.infra.memory.task_memory import get_task

        _task = get_task(session_id)
        _pending = str((_task or {}).get("pending") or "")
        _digest = str((_task or {}).get("working_digest") or "").strip()
    except Exception:
        _pending = ""
        _digest = ""
    # 待确认子分流（LLM 优先）：上游已分则复用；首出计划跳过
    _pending_intent = str(pending_intent or "").strip().lower()
    if _pending and not _pending_intent and not fresh_ideate:
        _pending_intent = classify_pending_turn(
            text,
            pending=_pending,
            digest=_digest,
            provider_id=str(provider_id or "").strip(),
            billing=billing if isinstance(billing, dict) else None,
            session_id=session_id,
        )
    clarify_pending = bool(
        ideate and _pending and _pending_intent == INTENT_CLARIFY
    )
    revise_pending = bool(
        ideate and _pending and _pending_intent == INTENT_REVISE
    )
    force_rerun = (
        is_go_now(
            text,
            pending=_pending,
            loose=True,
            pending_intent=_pending_intent,
        )
        or kind_key
        in {
            "investigate",
            "author",
        }
        or kind_key.startswith("run.")
    )
    if clarify_pending:
        messages.append(
            {
                "role": "user",
                "content": ideate_clarify_nudge(work_lane, digest=_digest),
            }
        )
    elif revise_pending or ideate:
        messages.append(
            {"role": "user", "content": ideate_plan_nudge(work_lane)}
        )
        ideate_nudged = True
    elif force_rerun and _pending_intent == INTENT_CONFIRM:
        # 用户已开干：先钉死「写/跑」，避免确认后狂读空耗猫粮
        messages.append(
            {"role": "user", "content": load_nudge("worker", "execute_now")}
        )
    elif force_rerun and not _pending:
        messages.append(
            {"role": "user", "content": load_nudge("worker", "execute_now")}
        )
    names = {
        spec.name
        for spec in catalog.list_tools()
        if spec.implemented and (allow is None or spec.name in allow)
    }
    extra = (
        dict(WORKER_OWN_EXTRA_BODY)
        if provider_id == WORKER_OWN_EXTRA_PROVIDER_ID
        else {}
    )
    tools_seen: List[Dict[str, Any]] = []
    zero_heal_active = False
    saw_rerun_after_zero = False
    tried_fps: set[str] = set()
    nudged_fps: set[str] = set()
    tried_briefs: Dict[str, str] = {}
    no_progress = 0
    last_fp: Optional[str] = None
    fp_streak = 0
    last_tool_name = ""
    name_streak = 0
    probe_streak = 0
    probe_stall_nudged = False
    _PROBE_TOOLS = frozenset({"read_file", "list_dir", "search_files"})
    _PROGRESS_TOOLS_PREFIX = ("write_", "create_", "patch_", "start_", "validate_")
    for _ in range(max_steps):
        messages = compact_working_messages(messages)
        messages = strip_tried_board(messages)
        board = build_tried_board(
            tried_briefs, max_items=WORKER_TRIED_BOARD_MAX_ITEMS
        )
        if board:
            messages.append(board)
        raw = ask(
            messages,
            provider_id=provider_id,
            max_tokens=WORKER_MAX_TOKENS,
            timeout_seconds=WORKER_TIMEOUT_SECONDS,
            extra_body=extra or None,
            ntq_phase="act" if provider_id == PRODUCT_PROVIDER_ID else "",
            ntq_intent="worker" if provider_id == PRODUCT_PROVIDER_ID else None,
            billing=billing,
        )
        chosen = decision(raw, names)
        tool = chosen.get("tool")
        if not tool:
            reply = usable_reply(chosen.get("reply"))
            if reply and zero_heal_active and not saw_rerun_after_zero:
                no_progress += 1
                if no_progress > WORKER_NO_PROGRESS_LIMIT:
                    return _stall_stop(
                        session_id, _no_progress_stop_reply(), tools_seen
                    )
                messages.append({"role": "assistant", "content": raw.strip() or "{}"})
                messages.append(
                    {
                        "role": "user",
                        "content": _zero_opportunity_heal_nudge(),
                    }
                )
                continue
            plan_shaped = bool(
                reply
                and (
                    is_test_plan_confirm(reply)
                    or is_portfolio_plan_confirm(reply)
                    or is_tag_plan_confirm(reply)
                )
            )
            # 笼统提问定案：确认卡「一句话」必须是可检验准则，禁止复读/空话
            criterion_bad = bool(
                plan_shaped
                and is_test_plan_confirm(reply)
                and not plan_criterion_ok(reply, user_text=text)
            )
            plan_ok = plan_shaped and not criterion_bad
            if clarify_pending and reply and not plan_shaped:
                # 追问算法：接受自然语言说明，保持 pending
                return {"reply": reply, "tools_seen": tools_seen}
            if reply and (
                plan_ok
                or (not ideate and is_next_step_offer(reply, tools_seen))
            ):
                if is_test_plan_confirm(reply):
                    set_pending(PENDING_PLAN_CONFIRM, session_id)
                    _remember_plan_digest(session_id, reply)
                elif is_portfolio_plan_confirm(reply):
                    set_pending(PENDING_PORTFOLIO_CONFIRM, session_id)
                    _remember_plan_digest(session_id, reply)
                elif is_tag_plan_confirm(reply):
                    set_pending(PENDING_TAG_PLAN_CONFIRM, session_id)
                    _remember_plan_digest(session_id, reply)
                # C5：确认单空转（无工具）可观测
                if plan_ok and not tools_seen and billing is not None:
                    from core.modules.agent.core.infra.llm.llm_trace import note_route_flag

                    note_route_flag(billing, "confirm_idle")
                return {"reply": reply, "tools_seen": tools_seen}
            if ideate and reply and (not plan_ok or criterion_bad):
                no_progress += 1
                if no_progress > WORKER_NO_PROGRESS_LIMIT:
                    return _stall_stop(
                        session_id, _no_progress_stop_reply(), tools_seen
                    )
                messages.append({"role": "assistant", "content": raw.strip() or "{}"})
                if clarify_pending:
                    redo = ideate_clarify_nudge(work_lane, digest=_digest)
                elif criterion_bad:
                    bad = extract_plan_one_liner(reply) or "（空）"
                    redo = (
                        f"「一句话」不合格（当前：{bad}）。"
                        "必须 invent 具体可检验准则（主题池+入场信号），"
                        "禁止复读用户原话或空话；然后仍用完整 ## 测试计划格式。"
                        "不要追问用户。确认前不要写盘工具。"
                    )
                elif not ideate_nudged:
                    redo = ideate_plan_nudge(work_lane)
                else:
                    redo = (
                        "请改成完整计划确认单格式（含 ## 标题、合格「一句话」准则、"
                        "与「请回复执行」），不要空聊、不要复读用户；确认前不要写盘工具。"
                    )
                messages.append({"role": "user", "content": redo})
                ideate_nudged = True
                continue
            if reply and (
                asks_user_permission(reply) or is_deferred_plan_reply(reply)
            ):
                no_progress += 1
                go_now = is_go_now(
                    text,
                    pending=_pending,
                    loose=True,
                    pending_intent=_pending_intent,
                )
                # 用户已说开测：A/B 空许可最多拦一次，再空转就短停，别烧猫粮
                if go_now and no_progress > 1:
                    return _stall_stop(
                        session_id, _go_now_stall_stop_reply(), tools_seen
                    )
                if no_progress > WORKER_NO_PROGRESS_LIMIT:
                    return _stall_stop(
                        session_id,
                        _go_now_stall_stop_reply()
                        if go_now
                        else _no_progress_stop_reply(),
                        tools_seen,
                    )
                messages.append({"role": "assistant", "content": raw.strip() or "{}"})
                messages.append(
                    {"role": "user", "content": load_nudge("worker", "no_permission")}
                )
                continue
            if reply and nav_patterns.looks_like_identity_dump(reply):
                no_progress += 1
                if no_progress > WORKER_NO_PROGRESS_LIMIT:
                    return _stall_stop(
                        session_id, _identity_dump_stop_reply(), tools_seen
                    )
                messages.append({"role": "assistant", "content": raw.strip() or "{}"})
                messages.append(
                    {
                        "role": "user",
                        "content": load_nudge("worker", "identity_dump"),
                    }
                )
                continue
            if reply:
                return {"reply": reply, "tools_seen": tools_seen}
            no_progress += 1
            if no_progress > WORKER_NO_PROGRESS_LIMIT:
                return _stall_stop(
                    session_id, _no_progress_stop_reply(), tools_seen
                )
            messages.append({"role": "assistant", "content": raw.strip() or "{}"})
            messages.append(
                {"role": "user", "content": load_nudge("worker", "empty_reply")}
            )
            continue
        tool_name = str(tool)
        if allow is not None and tool_name not in allow:
            no_progress += 1
            if no_progress > WORKER_NO_PROGRESS_LIMIT:
                return _stall_stop(
                    session_id, _no_progress_stop_reply(), tools_seen
                )
            messages.append({"role": "assistant", "content": raw.strip() or "{}"})
            messages.append(
                {
                    "role": "user",
                    "content": (
                        f"工具 {tool_name} 不在当前作业白名单。"
                        "请只用系统提示里列出的工具；若要换作业类型，先说明目标。"
                    ),
                }
            )
            continue
        arguments = chosen.get("arguments") or {}
        if not isinstance(arguments, dict):
            arguments = {}
        arguments = _normalize_tool_arguments(tool_name, arguments)
        if force_rerun and str(tool_name).startswith("start_"):
            arguments = {**arguments, "ignore_cache": True}
        fp = tool_call_fingerprint(tool_name, arguments)
        if fp in tried_fps:
            if fp in nudged_fps:
                return _stall_stop(
                    session_id, _repeat_tool_stop_reply(tool_name), tools_seen
                )
            no_progress += 1
            if no_progress > WORKER_NO_PROGRESS_LIMIT:
                return _stall_stop(
                    session_id, _no_progress_stop_reply(), tools_seen
                )
            nudged_fps.add(fp)
            messages.append({"role": "assistant", "content": raw.strip() or "{}"})
            messages.append(
                {
                    "role": "user",
                    "content": _reroute_tried_nudge(
                        tool_name,
                        arguments,
                        tried_briefs.get(fp, ""),
                    ),
                }
            )
            continue
        if fp == last_fp:
            fp_streak += 1
        else:
            last_fp = fp
            fp_streak = 1
        if tool_name == last_tool_name:
            name_streak += 1
        else:
            last_tool_name = tool_name
            name_streak = 1
        if fp_streak > WORKER_REPEAT_TOOL_LIMIT or name_streak > WORKER_REPEAT_TOOL_NAME_LIMIT:
            return _stall_stop(
                session_id, _repeat_tool_stop_reply(tool_name), tools_seen
            )
        if tool_name in _PROBE_TOOLS:
            probe_streak += 1
            if probe_streak > WORKER_PROBE_STREAK_LIMIT:
                return _stall_stop(
                    session_id, _probe_stall_stop_reply(), tools_seen
                )
        elif tool_name.startswith(_PROGRESS_TOOLS_PREFIX):
            probe_streak = 0
        result = use_tool(catalog, tool_name, arguments)
        tried_fps.add(fp)
        tried_briefs[fp] = _result_brief(tool_name, result)
        record_tool_seen(tools_seen, tool_name, result)
        if (
            result.get("already_done")
            or not result.get("ok")
            or tool_name in _PROBE_TOOLS
        ):
            # 成功空读也不算进展，避免换路径 read_file 重置预算后烧猫粮
            no_progress += 1
            if no_progress > WORKER_NO_PROGRESS_LIMIT:
                return _stall_stop(
                    session_id,
                    _probe_stall_stop_reply()
                    if tool_name in _PROBE_TOOLS
                    else _no_progress_stop_reply(),
                    tools_seen,
                )
        else:
            no_progress = 0
        if (
            tool_name in _PROBE_TOOLS
            and probe_streak >= WORKER_PROBE_STREAK_LIMIT
            and not probe_stall_nudged
        ):
            probe_stall_nudged = True
            # 工具结果之后立刻警告：下一轮必须写/跑，再空读会硬停
            # （警告挂在本轮结果后，见下方 messages 追加处）
            result = {
                **result,
                "note": (
                    str(result.get("note") or "").strip()
                    + "\n"
                    + load_nudge("worker", "probe_stall")
                ).strip(),
            }
        if zero_heal_active and tool_name.startswith("start_"):
            if str(result.get("status") or "") == "completed":
                saw_rerun_after_zero = True
        is_zero = is_zero_opportunity_report(tool_name, result)
        if is_zero and not saw_rerun_after_zero:
            zero_heal_active = True
            result = {**result, "note": _zero_opportunity_heal_nudge()}
        elif (
            zero_heal_active
            and saw_rerun_after_zero
            and tool_name == "read_report"
            and result.get("ok")
        ):
            zero_heal_active = False
        update_state_from_tool(result, session_id, tool_name=tool_name)
        tool_body = clip_tool_result_content(
            "工具结果：\n" + dumps_json(result)
        )
        messages.append({"role": "assistant", "content": raw.strip()})
        messages.append({"role": "user", "content": tool_body})
        if result.get("ok") and result.get("work_gate_switched"):
            allow, names, work_lane, work_kind, ideate = _refresh_work_gate(
                catalog,
                messages,
                work_lane=str(result.get("work_lane") or work_lane or ""),
                work_kind=str(result.get("work_kind") or work_kind or ""),
            )
            no_progress = 0
    raise AgentError("这一轮调用次数已到上限，已停止")


def _refresh_work_gate(
    catalog: ToolCatalog,
    messages: List[Dict[str, str]],
    *,
    work_lane: str,
    work_kind: str,
) -> tuple[Optional[set[str]], set[str], str, str, bool]:
    """handoff 后同轮切换白名单，并改写 system 工具表。"""
    lane = str(work_lane or "").strip()
    kind = str(work_kind or "").strip()
    allow_set = set(resolve_allowlist(lane, kind)) if lane else None
    names = {
        spec.name
        for spec in catalog.list_tools()
        if spec.implemented and (allow_set is None or spec.name in allow_set)
    }
    new_system = worker_system_prompt(
        catalog,
        allowed_tool_names=allow_set,
        work_lane=lane,
        work_kind=kind,
    )
    replaced = False
    for i, row in enumerate(messages):
        if row.get("role") == "system":
            messages[i] = {"role": "system", "content": new_system}
            replaced = True
            break
    if not replaced:
        messages.insert(0, {"role": "system", "content": new_system})
    label = f"{lane}.{kind}" if kind else lane or "worker"
    messages.append(
        {
            "role": "user",
            "content": (
                f"作业白名单已切换为 {label}。"
                "请立刻用系统提示里的新工具列表继续，不要空等用户再说「继续」。"
            ),
        }
    )
    return allow_set, names, lane, kind, kind == "ideate"


def _zero_opportunity_heal_nudge() -> str:
    return load_nudge("worker", "zero_opportunity")


def _reroute_tried_nudge(
    tool_name: str,
    arguments: Dict[str, Any],
    tried_brief: str,
) -> str:
    return load_nudge(
        "worker",
        "reroute_tried",
        variables={
            "tool": tool_name or "工具",
            "args": _args_brief(arguments) or "{}",
            "tried": str(tried_brief or "").strip() or "（见上文工具结果）",
        },
    )


def _args_brief(arguments: Dict[str, Any]) -> str:
    try:
        text = json.dumps(arguments, ensure_ascii=False, sort_keys=True)
    except (TypeError, ValueError):
        text = str(arguments)
    text = re.sub(r"\s+", " ", text.strip())
    if len(text) <= 80:
        return text
    return text[:79].rstrip() + "…"


def _result_brief(tool_name: str, result: Dict[str, Any]) -> str:
    if not isinstance(result, dict):
        return ""
    bits: List[str] = []
    if "ok" in result:
        bits.append(f"ok={result.get('ok')}")
    err = str(result.get("error") or "").strip()
    if err:
        bits.append(f"error={err[:40]}")
    if tool_name == "list_dir":
        path = str(result.get("path") or "").strip()
        if path:
            bits.append(f"path={path}")
        if result.get("count") is not None:
            bits.append(f"count={result.get('count')}")
        entries = result.get("entries")
        names: List[str] = []
        if isinstance(entries, list):
            for row in entries[:5]:
                if not isinstance(row, dict):
                    continue
                name = str(row.get("name") or "").strip()
                if not name:
                    continue
                kind = str(row.get("kind") or "").strip()
                names.append(f"{name}/" if kind == "dir" else name)
        if names:
            bits.append("例:" + ",".join(names))
        return " ".join(bits)
    status = str(result.get("status") or "").strip()
    if status:
        bits.append(f"status={status}")
    for key in ("key", "path", "task_id", "version_id"):
        val = result.get(key)
        if val is None or val == "":
            continue
        bits.append(f"{key}={val}")
        break
    return " ".join(bits)


def tool_call_fingerprint(tool: str, arguments: Dict[str, Any]) -> str:
    """稳定指纹：同名 + 规范化 arguments → 用于连击检测。"""
    name = str(tool or "").strip()
    try:
        body = json.dumps(
            _normalize_for_fingerprint(arguments),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        )
    except (TypeError, ValueError):
        body = str(arguments)
    return f"{name}|{body}"


def _normalize_for_fingerprint(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            str(k): _normalize_for_fingerprint(value[k])
            for k in sorted(value.keys(), key=lambda x: str(x))
        }
    if isinstance(value, (list, tuple)):
        return [_normalize_for_fingerprint(v) for v in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def _repeat_tool_stop_reply(tool_name: str) -> str:
    name = str(tool_name or "").strip() or "该工具"
    return (
        f"我连续多次调用了「{name}」却没有推进任务，已先停住以免空耗额度。"
        "请换个更具体的指示（例如直接说要改哪个文件、跑哪一步），或说「继续」并补充目标。"
    )


def _keep_awaiting_execute(session_id: str) -> None:
    """空转停住后仍挂待确认，下一句「执行」能续上任务。"""
    sid = str(session_id or "").strip()
    if sid:
        set_pending(PENDING_PLAN_CONFIRM, sid)


def _remember_plan_digest(session_id: str, reply: str) -> None:
    """把确认卡「一句话」写入 task.working_digest，供分流/后续轮记忆。"""
    sid = str(session_id or "").strip()
    if not sid:
        return
    line = extract_plan_one_liner(reply)
    if not line:
        return
    try:
        from core.modules.agent.core.infra.memory.task_memory import patch_task

        patch_task(sid, working_digest=line[:400])
    except Exception:
        return


def _stall_stop(
    session_id: str, reply: str, tools_seen: Sequence[Any]
) -> Dict[str, Any]:
    _keep_awaiting_execute(session_id)
    return {"reply": reply, "tools_seen": tools_seen}


def _no_progress_stop_reply() -> str:
    return (
        "这一段我反复空转（无效回复、重复探路或修错未推进），已先停住以免空耗额度。"
        "请给更具体的下一步（例如策略名、要改的文件、或直接说「执行」确认计划）。"
    )


def _identity_dump_stop_reply() -> str:
    return (
        "刚才我没有继续动手，还空说了一段能力介绍，已先停住以免再耗额度。"
        "请再说一次要改什么（例如「把 10/60、20/120 建成对照」），我直接接着改策略文件。"
    )


def _probe_stall_stop_reply() -> str:
    return (
        "我连续多次只读文件/目录却没有写策略或开跑，已先停住以免空耗额度。"
        "请直接说「继续写策略并开跑」，或指明策略名与要跑的一层（价格回测/机会盘点）。"
    )


def _go_now_stall_stop_reply() -> str:
    return (
        "你已经说了要测试，但我这轮又卡在选项/空转上了，先停住以免空耗额度。\n"
        "**请直接回复「执行」**（或「按价格侧 POC 开跑」），我马上写策略并开跑；"
        "缺财务数据会先只测价格侧，结果里说明缺口。"
    )


def _normalize_tool_arguments(tool: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
    """规范化易漂移参数，避免 strategies/ vs strategies 绕过已试审查。"""
    out = dict(arguments)
    name = str(tool or "").strip()
    if name == "list_dir":
        raw = out.get("path", "strategies")
        if isinstance(raw, str):
            out["path"] = normalize_userspace_rel(raw, default="strategies") or "strategies"
    elif name in {"read_file", "search_files"}:
        raw = out.get("path")
        if isinstance(raw, str) and raw.strip():
            out["path"] = normalize_userspace_rel(raw)
    return out


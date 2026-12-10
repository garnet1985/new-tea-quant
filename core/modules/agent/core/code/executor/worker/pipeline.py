"""干事者：工具循环写策略 / 跑回测。"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Sequence

from core.modules.agent.contracts import AgentError
from core.modules.agent.core.code.policy.conf import (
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
from core.modules.agent.core.code.executor.shared.complete import ask
from core.modules.agent.core.code.executor.shared.decision import decision, usable_reply
from core.modules.agent.core.code.executor.shared.json_safe import dumps_json
from core.modules.agent.core.code.infra.present.present import record_tool_seen
from core.modules.agent.core.code.executor.shared.prompt_loader import load_nudge
from core.modules.agent.core.code.executor.shared.use_tool import use_tool
from core.modules.agent.core.code.executor.worker.prompt import worker_system_prompt
from core.modules.agent.core.code.nav import patterns as nav_patterns
from core.modules.agent.core.code.infra.context.context_pack import (
    build_tried_board,
    clip_tool_result_content,
    compact_working_messages,
    strip_tried_board,
)
from core.modules.agent.core.code.tools.general.fs_read_cache import (
    clear_fs_read_cache,
    normalize_userspace_rel,
)
from core.modules.agent.core.code.infra.memory.session_store import (
    PENDING_PLAN_CONFIRM,
    PENDING_PORTFOLIO_CONFIRM,
    PENDING_TAG_PLAN_CONFIRM,
    set_pending,
    update_state_from_tool,
)
from core.modules.agent.core.code.executor.worker.work_lanes import (
    ideate_plan_nudge,
    is_go_now,
    is_plan_confirm_utterance,
    resolve_allowlist,
)
from core.modules.agent.core.code.tools.tool_catalog import ToolCatalog

_REPORT_TOOLS = frozenset(
    {
        "read_report",
        "list_strategy_summaries",
        "list_tag_summaries",
    }
)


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
) -> Dict[str, Any]:
    """返回 ``{reply, tools_seen}``，供 pipeline 的 present 阶段解析 scenario。

    ``allowed_tool_names`` 非空时只暴露并执行白名单内工具（work lane 闸）。
    ``work_kind=ideate`` 时强制先出计划确认单。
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
    try:
        from core.modules.agent.core.code.infra.memory.task_memory import get_task

        _task = get_task(session_id)
        _pending = str((_task or {}).get("pending") or "")
    except Exception:
        _pending = ""
    force_rerun = is_go_now(text, pending=_pending, loose=True) or kind_key in {
        "investigate",
        "author",
    } or kind_key.startswith("run.")
    if ideate:
        messages.append(
            {"role": "user", "content": ideate_plan_nudge(work_lane)}
        )
        ideate_nudged = True
    elif force_rerun:
        # 用户已开干：先钉死「写/跑」，避免确认后狂读空耗猫粮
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
            plan_ok = bool(
                reply
                and (
                    is_test_plan_confirm(reply)
                    or is_portfolio_plan_confirm(reply)
                    or is_tag_plan_confirm(reply)
                )
            )
            if reply and (
                plan_ok
                or (not ideate and is_next_step_offer(reply, tools_seen))
            ):
                if is_test_plan_confirm(reply):
                    set_pending(PENDING_PLAN_CONFIRM, session_id)
                elif is_portfolio_plan_confirm(reply):
                    set_pending(PENDING_PORTFOLIO_CONFIRM, session_id)
                elif is_tag_plan_confirm(reply):
                    set_pending(PENDING_TAG_PLAN_CONFIRM, session_id)
                # C5：确认单空转（无工具）可观测
                if plan_ok and not tools_seen and billing is not None:
                    from core.modules.agent.core.code.executor.shared.llm_trace import (
                        note_route_flag,
                    )

                    note_route_flag(billing, "confirm_idle")
                return {"reply": reply, "tools_seen": tools_seen}
            if ideate and reply and not plan_ok:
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
                            ideate_plan_nudge(work_lane)
                            if not ideate_nudged
                            else (
                                "请改成完整计划确认单格式（含 ## 标题与「确认执行请说执行」），"
                                "不要空聊；确认前不要调用写盘工具。"
                            )
                        ),
                    }
                )
                ideate_nudged = True
                continue
            if reply and (
                asks_user_permission(reply) or is_deferred_plan_reply(reply)
            ):
                no_progress += 1
                go_now = is_go_now(text, pending=_pending, loose=True)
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
            and _is_opportunity_report(tool_name, result)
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


def is_test_plan_confirm(reply: str) -> bool:
    """策略测试计划确认单：须含二级标题 + 请用户确认的 CTA。"""
    text = str(reply or "")
    if not re.search(r"##\s*(测试计划|回测计划)", text):
        return False
    return bool(
        re.search(
            r"(可行吗|需要改动|确认执行|请告诉我|请回复|说[「\"]?执行|"
            r"回复[「\"]?执行|直接说[「\"]?执行)",
            text,
        )
    )


def is_portfolio_plan_confirm(reply: str) -> bool:
    """资金模拟计划确认单：须含二级标题，避免「下一步邀请」里顺带提到计划名被误判。"""
    text = str(reply or "")
    if not re.search(r"##\s*(资金模拟计划|组合模拟计划|资金计划)", text):
        return False
    return bool(
        re.search(
            r"(可行吗|需要改动|确认执行|请告诉我|说[「\"]?执行)",
            text,
        )
    )


def is_tag_plan_confirm(reply: str) -> bool:
    """特征标签计划确认单：须含二级标题 + CTA。"""
    text = str(reply or "")
    if not re.search(
        r"##\s*(特征标签计划|标签计算计划|打标计划|标签计划)",
        text,
    ):
        return False
    return bool(
        re.search(
            r"(可行吗|需要改动|确认执行|请告诉我|说[「\"]?执行)",
            text,
        )
    )


def is_next_step_offer(reply: str, tools_seen: Sequence[Dict[str, Any]]) -> bool:
    """报告后的下一步邀请：本轮已读过报告，且提出资金/归因/滚动等可选下一步。"""
    if not _saw_report_tool(tools_seen):
        return False
    text = str(reply or "")
    if is_portfolio_plan_confirm(text) or is_tag_plan_confirm(text):
        return False
    if not re.search(r"(要不要|要我帮你|可以接着|下一步)", text):
        return False
    return bool(
        re.search(
            r"(资金|portfolio|归因|止盈|止损|滚动|多区间|多时段|扫描|本金|标签|打标|特征标签|增量)",
            text,
        )
    )


def asks_user_permission(reply: str) -> bool:
    """中途空许可请示。不含「要不要试试…归因/资金/滚动」类下一步。"""
    text = str(reply or "")
    if (
        is_test_plan_confirm(text)
        or is_portfolio_plan_confirm(text)
        or is_tag_plan_confirm(text)
    ):
        return False
    if re.search(
        r"要不要(试试|用).+(资金|portfolio|归因|止盈|止损|滚动|多区间|本金|标签|打标)",
        text,
    ):
        return False
    # 用户已说开测，却甩 A/B 让再选一次
    if re.search(
        r"(请回复|请回|回我|选一下|请选择).{0,12}[AaBb]|"
        r"(方案|选项|路径)\s*[AaBb]|"
        r"两条路|两种做法|"
        r"先跑\s*A|补数据.{0,6}B|"
        r"回[「\"]?[AaBb][」\"]?|"
        r"要不要先(补|做).{0,12}(数据|财务)",
        text,
    ):
        return True
    return bool(
        re.search(
            r"(要我改|要不要改|要我帮你改|是否(?:要|需要)?改|要我重跑|要不要重跑|"
            r"要我继续|要不要继续|需要我改|方便我改吗|可以改吗|要我直接改)",
            text,
        )
    )


def is_deferred_plan_reply(reply: str) -> bool:
    text = str(reply or "")
    if (
        is_test_plan_confirm(text)
        or is_portfolio_plan_confirm(text)
        or is_tag_plan_confirm(text)
    ):
        return False
    if re.search(
        r"(结论如下|敏感度|卡玛|夏普|总收益|机会总数|归因报告|group_id)",
        text,
    ):
        return False
    return bool(
        re.search(
            r"(我接下来会|下一步我会|这一步必须先|在真正跑出结果之前|"
            r"需要先把|必须先把|然后重跑|然后再读)",
            text,
        )
    )


def _is_opportunity_report(tool_name: str, result: Dict[str, Any]) -> bool:
    """read_report 的 execution / scan（零机会自愈只认这两类）。"""
    if str(tool_name or "").strip() != "read_report":
        return False
    if not isinstance(result, dict):
        return False
    return str(result.get("kind") or "").strip() in {"execution", "scan"}


def is_zero_opportunity_report(tool_name: str, result: Dict[str, Any]) -> bool:
    if not isinstance(result, dict) or not result.get("ok"):
        return False
    if not _is_opportunity_report(tool_name, result):
        return False
    if str(result.get("kind") or "").strip() == "scan":
        return _as_nonneg_int(result.get("total_opportunities")) == 0
    # 多层一次读：任一层机会/交易为 0 即触发自愈
    layers = result.get("layers")
    if isinstance(layers, dict) and layers:
        for layer_name, body in layers.items():
            if not isinstance(body, dict) or not body.get("ok"):
                continue
            summary = body.get("summary") if isinstance(body.get("summary"), dict) else {}
            if _layer_summary_is_zero(str(layer_name), summary, body):
                return True
        return False
    summary = result.get("summary") if isinstance(result.get("summary"), dict) else {}
    layer = str(result.get("layer") or "").strip()
    return _layer_summary_is_zero(layer, summary, result)


def _layer_summary_is_zero(
    layer: str, summary: Dict[str, Any], fallback: Dict[str, Any]
) -> bool:
    if layer == "portfolio":
        return _as_nonneg_int(summary.get("total_trades")) == 0
    if layer == "price":
        return _as_nonneg_int(summary.get("total_investments")) == 0
    if "total_opportunities" in summary:
        return _as_nonneg_int(summary.get("total_opportunities")) == 0
    return _as_nonneg_int(fallback.get("total_opportunities")) == 0


def _saw_report_tool(tools_seen: Sequence[Dict[str, Any]]) -> bool:
    for item in tools_seen or ():
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or item.get("tool") or "").strip()
        if name in _REPORT_TOOLS:
            return True
    return False


def _as_nonneg_int(value: Any) -> Optional[int]:
    try:
        number = int(float(value))
    except (TypeError, ValueError):
        return None
    return number if number >= 0 else None

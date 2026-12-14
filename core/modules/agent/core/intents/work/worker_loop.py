"""work LLM 工具环：写策略 / 跑回测 / 打标等。

自 legacy ``executor/worker/pipeline`` 迁入；计划确认卡识别走 ``reply_detect``。
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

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
    WORKER_RUNNING_POLL_LIMIT,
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
from core.modules.agent.core.intents.work.doc_catalog import (
    HOWTO_CARDS,
    catalog_index_text,
    doc_read_key_for_card,
    resolve_and_load,
)
from core.modules.agent.core.intents.work.plan_object import (
    parse_plan_obj,
    plan_obj_ok,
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
    # P2-lite：策略执行管的确定性步骤由 harness 直接推进（读报告 / 断点续跑 start /
    # 缺目录 create），LLM 只留内容槽（write、修错、叙述）——这些步骤结构上不再空转
    guided = (
        str(work_lane or "").strip() == "strategy"
        and (
            kind_key == "investigate"
            or kind_key == "ops.scan"
            or kind_key.startswith("run.")
        )
    )
    auto_started = False
    # 改准则 / 修错 / 开干：start_* 强制 ignore_cache（pending 默认开干不靠口令正则）
    _pending = ""
    _digest = ""
    _task: Any = None
    _task_plan: Any = None
    try:
        from core.modules.agent.core.infra.memory.task_memory import get_task

        _task = get_task(session_id)
        _pending = str((_task or {}).get("pending") or "")
        _digest = str((_task or {}).get("working_digest") or "").strip()
        if isinstance(_task, dict):
            _task_plan = _task.get("plan") or None
    except Exception:
        _pending = ""
        _digest = ""
        _task = None
        _task_plan = None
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
            {
                "role": "user",
                "content": ideate_plan_nudge(work_lane, plan=_task_plan),
            }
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
    # 本地步骤：目录是否已在 / 是否已有结果——写进上下文；有结果则强制先读报告
    _strategy_key = ""
    _strategy_exists = False
    _result_version = ""
    need_read_report = False
    empty_report_reads = 0
    _stage_live = ""
    _entry_stage = ""
    _job_hint = ""
    if isinstance(_task, dict):
        _binding = _task.get("binding")
        if isinstance(_binding, dict):
            _job_hint = str(_binding.get("job") or "").strip()
    if str(work_lane or "").strip() == "strategy" and not ideate:
        try:
            from core.modules.agent.core.intents.work.strategy_presence import (
                latest_simulation_version,
                resolve_strategy_presence,
                strategy_presence_nudge,
            )

            _strategy_key, _strategy_exists = resolve_strategy_presence(
                task=_task if isinstance(_task, dict) else None
            )
            if _strategy_key:
                _result_version = latest_simulation_version(_strategy_key)
            _stage = ""
            if isinstance(_task, dict):
                _stage = str(_task.get("stage") or "").strip()
            _stage_live = _stage
            _entry_stage = _stage
            presence = strategy_presence_nudge(
                _strategy_key,
                exists=_strategy_exists,
                result_version=_result_version,
                stage=_stage,
            )
            if presence:
                messages.append({"role": "user", "content": presence})
            # 报告已交付（reported）或正在改文件（written/validated）：不要为了旧版本再强制解读
            if _result_version and _stage not in {"written", "validated", "reported"}:
                need_read_report = True
                messages.append(
                    {
                        "role": "user",
                        "content": load_nudge("worker", "read_report_now"),
                    }
                )
        except Exception:
            _strategy_key = ""
            _strategy_exists = False
            _result_version = ""
            need_read_report = False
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
    # 写策略失败后：必须先读一篇「尚未读过」的说明书/模板，再允许 write/validate/start
    tried_docs: set[str] = set()
    tried_howto_ids: set[str] = set()
    doc_heal_pending = False
    doc_heal_blocks = 0
    no_progress = 0
    last_fp: Optional[str] = None
    fp_streak = 0
    last_tool_name = ""
    name_streak = 0
    probe_streak = 0
    probe_stall_nudged = False
    running_polls = 0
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
        auto_chosen = None
        if guided:
            auto_chosen = _guided_auto_step(
                stage=_stage_live,
                entry_stage=_entry_stage,
                key=_strategy_key,
                exists=_strategy_exists,
                need_read_report=need_read_report,
                result_version=_result_version,
                job_hint=_job_hint,
                kind=kind_key,
                auto_started=auto_started,
                names=names,
            )
        if auto_chosen is not None:
            # harness 直接推进确定性步骤：本轮不调用模型
            chosen = auto_chosen
            raw = "（系统按管线进度自动推进该步骤，未调用模型）"
            if str(chosen.get("tool") or "") == "start_strategy_job":
                auto_started = True
        else:
            try:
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
            except AgentError as exc:
                # 官网/供应商空响应：勿整轮炸死；短催一次，超限再停
                err = str(exc or "")
                emptyish = ("没有返回内容" in err) or ("空响应" in err) or ("应答超时" in err)
                no_progress += 1
                if (not emptyish) or no_progress > WORKER_NO_PROGRESS_LIMIT:
                    if emptyish:
                        return _stall_stop(
                            session_id, _provider_empty_stop_reply(err), tools_seen
                        )
                    raise
                messages.append(
                    {
                        "role": "user",
                        "content": load_nudge("worker", "provider_empty"),
                    }
                )
                continue
            chosen = decision(raw, names)
        tool = chosen.get("tool")
        if not tool:
            reply = usable_reply(chosen.get("reply"))
            action_field = str(chosen.get("action") or "").strip().lower()
            # 开跑后 / 本地已有结果：禁止未读报告就 reply
            if reply and need_read_report:
                no_progress += 1
                if no_progress > WORKER_NO_PROGRESS_LIMIT:
                    return _stall_stop(
                        session_id, _no_progress_stop_reply(), tools_seen
                    )
                messages.append({"role": "assistant", "content": raw.strip() or "{}"})
                messages.append(
                    {
                        "role": "user",
                        "content": load_nudge("worker", "read_report_now"),
                    }
                )
                continue
            if reply and zero_heal_active and not saw_rerun_after_zero:
                # 已读到 0 机会：允许先如实交代结果；未点明 0 机会则继续催修
                if _reply_acknowledges_zero_opportunity(reply):
                    return {"reply": reply, "tools_seen": tools_seen}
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
            # P1 结构化协议：plan 对象优先；确认卡正则降级为过渡兜底
            struct_plan = parse_plan_obj(chosen)
            struct_bad = struct_plan is not None and not plan_obj_ok(
                struct_plan, user_text=text
            )
            if struct_bad:
                struct_plan = None
            card_kind = _card_kind_of(reply)
            plan_shaped = bool(reply and card_kind)
            # 笼统提问定案：确认卡「一句话」必须是可检验准则，禁止复读/空话
            criterion_bad = bool(
                struct_bad
                or (
                    plan_shaped
                    and card_kind == "test"
                    and struct_plan is None
                    and not plan_criterion_ok(reply, user_text=text)
                )
            )
            plan_ok = struct_plan is not None or (
                plan_shaped and not criterion_bad
            )
            if (
                clarify_pending
                and reply
                and not plan_shaped
                and struct_plan is None
                and action_field != "ask"
            ):
                # 追问算法：接受自然语言说明，保持 pending
                return {"reply": reply, "tools_seen": tools_seen}
            if (
                reply
                and action_field == "deliver"
                and not plan_shaped
                and struct_plan is None
            ):
                # 模型自声明最终交付；未读报告/零机会闸已在其上方把关
                return {"reply": reply, "tools_seen": tools_seen}
            if reply and (
                plan_ok
                or (not ideate and is_next_step_offer(reply, tools_seen))
            ):
                plan_kind = card_kind or str(
                    (struct_plan or {}).get("kind") or "test"
                )
                if plan_kind == "portfolio":
                    set_pending(PENDING_PORTFOLIO_CONFIRM, session_id)
                elif plan_kind == "tag":
                    set_pending(PENDING_TAG_PLAN_CONFIRM, session_id)
                else:
                    set_pending(PENDING_PLAN_CONFIRM, session_id)
                _remember_plan(session_id, struct_plan, reply)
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
                elif struct_bad:
                    redo = (
                        "plan 对象不合格：one_liner 必须是具体可检验准则"
                        "（主题池+入场信号），禁止复读用户原话或空话。"
                        '重新输出 {"action":"propose_plan","plan":{…},"reply":"<短确认卡>"}；'
                        "不要追问用户。确认前不要写盘工具。"
                    )
                elif criterion_bad:
                    bad = extract_plan_one_liner(reply) or "（空）"
                    redo = (
                        f"「一句话」不合格（当前：{bad}）。"
                        "必须 invent 具体可检验准则（主题池+入场信号），"
                        "禁止复读用户原话或空话；并带 plan 对象"
                        '（{"action":"propose_plan","plan":{…}}）。'
                        "不要追问用户。确认前不要写盘工具。"
                    )
                elif not ideate_nudged:
                    redo = ideate_plan_nudge(work_lane, plan=_task_plan)
                else:
                    redo = (
                        "请改成完整计划确认单格式（plan 对象 + ## 标题、"
                        "合格「一句话」准则、与「请回复执行」），"
                        "不要空聊、不要复读用户；确认前不要写盘工具。"
                    )
                messages.append({"role": "user", "content": redo})
                ideate_nudged = True
                continue
            if reply and (
                action_field == "ask"
                or asks_user_permission(reply)
                or is_deferred_plan_reply(reply)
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
        # 写策略失败后的硬闸：未读新文档前禁止再 write/validate/start
        if doc_heal_pending and _is_strategy_mutate_call(tool_name, arguments):
            doc_heal_blocks += 1
            if doc_heal_blocks > 2:
                no_progress += 1
                if no_progress > WORKER_NO_PROGRESS_LIMIT:
                    return _stall_stop(
                        session_id, _no_progress_stop_reply(), tools_seen
                    )
            messages.append({"role": "assistant", "content": raw.strip() or "{}"})
            messages.append(
                {
                    "role": "user",
                    "content": _doc_heal_gate_nudge(tried_howto_ids),
                }
            )
            continue
        fp = tool_call_fingerprint(tool_name, arguments)
        # 后台作业轮询：同一 read_report 上一结果仍在 running/pending/queued
        # → 重打是合法轮询，不算重复/连击违约（有界，见 read_report 结果分支）
        if tool_name == "read_report" and any(
            f"status={s}" in (tried_briefs.get(fp) or "")
            for s in ("running", "pending", "queued")
        ):
            tried_fps.discard(fp)
            nudged_fps.discard(fp)
            # 连击计数一并复位：本轮按新的一跳计
            last_fp = None
            last_tool_name = ""
        if fp in tried_fps:
            if fp in nudged_fps:
                return _stall_stop(
                    session_id,
                    _repeat_tool_stop_reply(tool_name),
                    tools_seen,
                    last_tool=tool_name,
                )
            no_progress += 1
            if no_progress > WORKER_NO_PROGRESS_LIMIT:
                return _stall_stop(
                    session_id,
                    _no_progress_stop_reply(),
                    tools_seen,
                    last_tool=tool_name,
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
        # strategy_ops / tag_ops 等是多 action 门面：create→write→validate 必须能连跑；
        # 同名连击只按「工具:action」计，避免把正常流水线误杀成空转。
        streak_key = _tool_name_streak_key(tool_name, arguments)
        if streak_key == last_tool_name:
            name_streak += 1
        else:
            last_tool_name = streak_key
            name_streak = 1
        if fp_streak > WORKER_REPEAT_TOOL_LIMIT or name_streak > WORKER_REPEAT_TOOL_NAME_LIMIT:
            last_brief = ""
            if last_fp and last_fp in tried_briefs:
                last_brief = tried_briefs[last_fp]
            elif tried_briefs:
                last_brief = next(reversed(list(tried_briefs.values())))
            return _stall_stop(
                session_id,
                _repeat_tool_stop_reply(tool_name, last_brief=last_brief),
                tools_seen,
                last_tool=tool_name,
            )
        if tool_name in _PROBE_TOOLS:
            probe_streak += 1
            if probe_streak > WORKER_PROBE_STREAK_LIMIT:
                return _stall_stop(
                    session_id,
                    _probe_stall_stop_reply(),
                    tools_seen,
                    last_tool=tool_name,
                )
        elif tool_name.startswith(_PROGRESS_TOOLS_PREFIX):
            probe_streak = 0
        # 本地硬闸：目录已在仍 create → 不调工具，直接 already_done + 催 write
        if (
            tool_name == "strategy_ops"
            and str(arguments.get("action") or "").strip().lower() == "create"
        ):
            create_key = str(arguments.get("key") or _strategy_key or "").strip()
            exists_now = _strategy_exists
            if create_key and (
                not _strategy_key or create_key != _strategy_key
            ):
                try:
                    from core.modules.agent.core.tools.strategy._strategy_key import (
                        strategy_dir_exists,
                    )

                    exists_now = strategy_dir_exists(create_key)
                except Exception:
                    exists_now = False
            if exists_now:
                result = {
                    "ok": True,
                    "already_done": True,
                    "action": "create",
                    "key": create_key,
                    "note": (
                        "【本地闸】目录已存在，已跳过 create。"
                        "下一步 write/patch → validate → start_strategy_job。"
                    ),
                }
                tried_fps.add(fp)
                tried_briefs[fp] = _result_brief(tool_name, result)
                record_tool_seen(tools_seen, tool_name, result)
                no_progress += 1
                if no_progress > WORKER_NO_PROGRESS_LIMIT:
                    return _stall_stop(
                        session_id, _no_progress_stop_reply(), tools_seen
                    )
                tool_body = clip_tool_result_content(
                    "工具结果：\n" + dumps_json(result)
                )
                messages.append({"role": "assistant", "content": raw.strip()})
                messages.append({"role": "user", "content": tool_body})
                messages.append(
                    {
                        "role": "user",
                        "content": (
                            "目录已存在（本地闸跳过 create）。禁止再调 create。"
                            "立刻 strategy_ops action=write（或 patch）→ validate → start_strategy_job。"
                        ),
                    }
                )
                continue
        if (
            tool_name == "read_report"
            and empty_report_reads >= 1
            and not _result_version
            and _stage_live != "running"
        ):
            return _stall_stop(
                session_id,
                "还没有回测结果，我不再反复读报告。"
                "请再回复「执行」，我会直接写策略并开跑。",
                tools_seen,
                last_tool="read_report",
            )
        result = use_tool(catalog, tool_name, arguments)
        # create「已存在」：幂等 already_done（工具层应已处理；此处兜底，避免当失败去注入 how-to）
        if (
            tool_name == "strategy_ops"
            and str(arguments.get("action") or "").strip().lower() == "create"
            and not result.get("ok")
            and "已存在" in str(result.get("error") or "")
        ):
            result = {
                **result,
                "ok": True,
                "already_done": True,
                "error": "",
                "note": (
                    str(result.get("note") or "").strip()
                    + " 目录已存在，跳过 create；下一步 write→validate→start。"
                ).strip(),
            }
        # 本轮刚 create 成功 → 后续同 bubble 禁止再 create
        if (
            tool_name == "strategy_ops"
            and str(arguments.get("action") or "").strip().lower() == "create"
            and result.get("ok")
        ):
            _strategy_exists = True
            created_key = str(
                arguments.get("key") or result.get("key") or _strategy_key or ""
            ).strip()
            if created_key:
                _strategy_key = created_key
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
                    last_tool=tool_name,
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
        # 成功读到「新」文档 → 解除写盘闸，允许按文档改写
        doc_key = _doc_read_key(tool_name, arguments)
        if (
            doc_key
            and result.get("ok")
            and tool_name in {"read_file", "search_files", "search_knowledge"}
        ):
            is_new_doc = doc_key not in tried_docs
            tried_docs.add(doc_key)
            howto_id = _howto_id_from_doc_key(doc_key)
            if howto_id:
                tried_howto_ids.add(howto_id)
            if doc_heal_pending and is_new_doc:
                doc_heal_pending = False
                doc_heal_blocks = 0
                no_progress = 0
            elif doc_heal_pending and not is_new_doc:
                result = {
                    **result,
                    "note": (
                        str(result.get("note") or "").strip()
                        + "\n"
                        + _doc_heal_gate_nudge(tried_howto_ids)
                    ).strip(),
                }
        # validate / write / start 失败：短目录 LLM/启发式选卡并注入正文
        mutate_failed = False
        heal_kind = ""
        if tool_name == "strategy_ops" and not result.get("ok"):
            action = str(arguments.get("action") or result.get("action") or "").strip()
            if action in {"validate", "write", "create", "patch"}:
                mutate_failed = True
                heal_kind = "validate"
        if tool_name == "start_strategy_job" and (
            not result.get("ok")
            or str(result.get("status") or "").strip().lower()
            in {"failed", "error"}
        ):
            mutate_failed = True
            heal_kind = "start"
            # status=failed 时部分 handler 仍带 ok=True；按无进展计，逼出修复
            if result.get("ok") and str(result.get("status") or "").lower() in {
                "failed",
                "error",
            }:
                result = {**result, "ok": False}
        inject_nudge = ""
        if mutate_failed:
            inject_nudge = _inject_howto_heal(
                result,
                kind=heal_kind or "validate",
                tried_howto_ids=tried_howto_ids,
                tried_docs=tried_docs,
                provider_id=str(provider_id or "").strip(),
                billing=billing if isinstance(billing, dict) else None,
                session_id=session_id,
            )
            # 已注入新 how-to → 允许下一刀改写；勿再拦 write
            doc_heal_pending = False
            doc_heal_blocks = 0
        _state_now = update_state_from_tool(result, session_id, tool_name=tool_name)
        if isinstance(_state_now, dict):
            _task_now = _state_now.get("task")
            if isinstance(_task_now, dict):
                _stage_live = str(_task_now.get("stage") or "").strip()
        tool_body = clip_tool_result_content(
            "工具结果：\n" + dumps_json(result)
        )
        messages.append({"role": "assistant", "content": raw.strip()})
        messages.append({"role": "user", "content": tool_body})
        if inject_nudge:
            messages.append({"role": "user", "content": inject_nudge})
        if (
            tool_name == "strategy_ops"
            and str(arguments.get("action") or "").strip() == "create"
            and result.get("already_done")
        ):
            # 目录已在：禁止再 create，逼 write→validate→start
            messages.append(
                {
                    "role": "user",
                    "content": (
                        "目录已存在（create 已跳过）。禁止再调 create。"
                        "立刻 strategy_ops action=write（或 patch）→ validate → start_strategy_job。"
                    ),
                }
            )
        if (
            tool_name == "strategy_ops"
            and str(arguments.get("action") or "").strip() == "validate"
            and result.get("ok")
            and force_rerun
        ):
            # validate 已过：下一刀必须开跑，别再空转 ops
            messages.append(
                {
                    "role": "user",
                    "content": load_nudge("worker", "execute_now"),
                }
            )
        # start 已受理（running/completed）→ 必须读报告，禁止直接收束
        if tool_name == "start_strategy_job" and result.get("ok"):
            empty_report_reads = 0
            need_read_report = True
            messages.append(
                {
                    "role": "user",
                    "content": load_nudge("worker", "read_report_now"),
                }
            )
        if tool_name == "read_report" and not result.get("ok"):
            err = str(result.get("error") or "")
            if _stage_live != "running" and (
                "没有可读" in err or "不存在" in err or "找不到" in err
            ):
                empty_report_reads += 1
                messages.append(
                    {
                        "role": "user",
                        "content": (
                            "没有报告。禁止再调用 read_report。"
                            "下一步写好入场逻辑后 start_strategy_job。"
                        ),
                    }
                )
        if tool_name == "read_report" and result.get("ok"):
            status = str(result.get("status") or "").strip().lower()
            # 仍在跑：有界轮询；超限则优雅收束交还话筒（挂 pending，断点续读）
            if status in {"running", "pending", "queued"}:
                running_polls += 1
                if running_polls > WORKER_RUNNING_POLL_LIMIT:
                    return _stall_stop(
                        session_id,
                        _job_polling_suspend_reply(),
                        tools_seen,
                        last_tool="read_report",
                        label="job_polling",
                    )
                need_read_report = True
                messages.append(
                    {
                        "role": "user",
                        "content": load_nudge("worker", "read_report_now"),
                    }
                )
            else:
                running_polls = 0
                need_read_report = False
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


def _job_from_kind(kind: str) -> str:
    """run.* / ops.scan → start_strategy_job 的 job 名。"""
    key = str(kind or "").strip()
    if key.startswith("run."):
        return key.partition(".")[2].strip() or ""
    if key == "ops.scan":
        return "scan"
    return ""


def _guided_auto_step(
    *,
    stage: str,
    entry_stage: str,
    key: str,
    exists: bool,
    need_read_report: bool,
    result_version: str,
    job_hint: str,
    kind: str,
    auto_started: bool,
    names: set[str],
) -> Optional[Dict[str, Any]]:
    """P2-lite：策略执行管的确定性步骤由 harness 直接推进，不耗 LLM。

    只接管幂等/无歧义步骤：
    - 读报告：gate 已要求（need_read_report）或作业运行中（stage=running）→ 直接读
    - 断点续跑的 start：进本 bubble 时 stage 已是 validated（上轮 validate 过没开跑）
      → 直接开跑（ignore_cache），不再靠 nudge 劝模型
    - 缺目录 create：开跑前目录尚不存在 → 直接建
    写内容 / 修错 / 叙述仍归模型；start 失败也交回模型走 heal。
    """
    k = str(key or "").strip()
    if not k:
        return None
    if (
        need_read_report or str(stage or "") == "running"
    ) and "read_report" in names:
        args: Dict[str, Any] = {
            "kind": "execution",
            "key": k,
            "layers": ["enum", "price"],
        }
        if str(result_version or "").strip():
            args["version_id"] = str(result_version).strip()
        return {"tool": "read_report", "arguments": args}
    if (
        not auto_started
        and str(stage or "") == "validated"
        and str(entry_stage or "") == "validated"
        and "start_strategy_job" in names
    ):
        job = (
            str(job_hint or "").strip()
            or _job_from_kind(kind)
            or "price_factor"
        )
        return {
            "tool": "start_strategy_job",
            "arguments": {"job": job, "key": k, "ignore_cache": True},
        }
    if (
        str(stage or "") in ("", "planned")
        and not exists
        and "strategy_ops" in names
    ):
        return {"tool": "strategy_ops", "arguments": {"action": "create", "key": k}}
    return None


def _zero_opportunity_heal_nudge() -> str:
    return load_nudge("worker", "zero_opportunity")


def _reply_acknowledges_zero_opportunity(reply: str) -> bool:
    """用户可见回复是否已点明「机会为 0」——允许先交代本地结果再谈怎么改。"""
    text = str(reply or "")
    return bool(
        re.search(
            r"("
            r"机会.{0,8}(为)?\s*0|0\s*(个|次)?机会|没有机会|无机会|"
            r"机会数\s*[=：:]\s*0|total_opportunities\s*[=：:]\s*0"
            r")",
            text,
            re.I,
        )
    )


def _is_strategy_mutate_call(tool: str, arguments: Dict[str, Any]) -> bool:
    name = str(tool or "").strip()
    if name == "start_strategy_job":
        return True
    if name != "strategy_ops":
        return False
    action = str((arguments or {}).get("action") or "").strip().lower()
    return action in {"validate", "write", "create", "patch"}


def _doc_read_key(tool: str, arguments: Dict[str, Any]) -> str:
    """稳定文档键：用于「已读过 / 必须换一篇」。"""
    name = str(tool or "").strip()
    args = arguments if isinstance(arguments, dict) else {}
    if name == "read_file":
        root = str(args.get("root") or "userspace").strip().lower() or "userspace"
        module = str(args.get("module") or "").strip()
        path = str(args.get("path") or "").strip().replace("\\", "/").lstrip("/")
        if not path:
            return ""
        return f"read:{root}:{module}:{path}"
    if name == "search_files":
        root = str(args.get("root") or "userspace").strip().lower() or "userspace"
        module = str(args.get("module") or "").strip()
        query = str(args.get("query") or args.get("pattern") or "").strip().lower()
        if not query and root == "userspace":
            return ""
        return f"search:{root}:{module}:{query}"
    if name == "search_knowledge":
        query = str(args.get("query") or "").strip().lower()
        return f"wiki:{query}" if query else ""
    return ""


def _howto_id_from_doc_key(doc_key: str) -> str:
    key = str(doc_key or "")
    for card in HOWTO_CARDS:
        if card.path and card.path in key:
            return card.doc_id
    return ""


def _format_tried_ids(tried_ids: set[str]) -> str:
    if not tried_ids:
        return "（尚无）"
    return "、".join(sorted(tried_ids)[:12])


def _format_doc_candidates(tried_ids: set[str]) -> str:
    return catalog_index_text(exclude_ids=sorted(tried_ids))


def _doc_heal_gate_nudge(tried_ids: set[str]) -> str:
    return load_nudge(
        "worker",
        "doc_heal_gate",
        variables={
            "tried_docs": _format_tried_ids(tried_ids),
            "candidates": _format_doc_candidates(tried_ids),
        },
    )


def _result_error_hint(result: Dict[str, Any]) -> str:
    errs = result.get("errors")
    if isinstance(errs, list) and errs:
        return "；".join(str(x) for x in errs[:8])
    for key in ("error", "message", "detail"):
        text = str(result.get(key) or "").strip()
        if text:
            return text
    return dumps_json(result)[:800]


def _inject_howto_heal(
    result: Dict[str, Any],
    *,
    kind: str,
    tried_howto_ids: set[str],
    tried_docs: set[str],
    provider_id: str,
    billing: Optional[Dict[str, Any]],
    session_id: str,
) -> str:
    """短目录选卡 → 注入正文；标记已用 id。"""
    hint = _result_error_hint(result)
    card, body = resolve_and_load(
        hint,
        tried_ids=sorted(tried_howto_ids),
        provider_id=provider_id,
        billing=billing,
        session_id=session_id,
    )
    tried_howto_ids.add(card.doc_id)
    tried_docs.add(doc_read_key_for_card(card))
    if not body:
        body = f"（未能加载 {card.path}；请 read_file 该 path）"
    # 注入宜短：过长会拖垮下一轮 worker（官网易空响应）
    if len(body) > 2_500:
        body = body[:2_500].rstrip() + "\n…\n"
    section = "start_job_heal" if kind == "start" else "validate_heal"
    return load_nudge(
        "worker",
        section,
        variables={
            "errors": hint or "（见工具结果）",
            "tried_docs": _format_tried_ids(tried_howto_ids),
            "doc_id": card.doc_id,
            "doc_body": body,
            "candidates": _format_doc_candidates(tried_howto_ids),
        },
    )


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


def _repeat_tool_stop_reply(tool_name: str, *, last_brief: str = "") -> str:
    name = str(tool_name or "").strip() or "该工具"
    tip = str(last_brief or "").strip()
    tip_line = f"\n最近一次工具结果摘要：{tip}" if tip else ""
    if name == "strategy_ops":
        return (
            "我连续多次调用了「strategy_ops」却没有推进（同一 action 连打，"
            "常见是目录已存在仍反复 create，或 validate 通过后未 start）。"
            "已先停住以免空耗额度。"
            f"{tip_line}\n"
            "**请再回复「执行」**：我会按 create（若缺目录）→ write→validate→start 重跑；"
            "若仍失败，请改用自备模型或稍后再试（官网刚才可能空响应）。"
        )
    return (
        f"我连续多次调用了「{name}」却没有推进任务，已先停住以免空耗额度。"
        f"{tip_line}"
        "请换个更具体的指示（例如直接说要改哪个文件、跑哪一步），或说「继续」并补充目标。"
    )


def _provider_empty_stop_reply(err: str = "") -> str:
    tip = str(err or "").strip()
    extra = f"（{tip}）" if tip else ""
    return (
        f"官网模型本轮没有返回可用内容{extra}，我已停住以免空耗额度。"
        "请稍后再发「执行」，或到设置切换自备 Provider 后重试。"
    )


def _keep_awaiting_execute(session_id: str) -> None:
    """空转停住后仍挂待确认，下一句「执行」能续上任务。"""
    sid = str(session_id or "").strip()
    if sid:
        set_pending(PENDING_PLAN_CONFIRM, sid)


def _card_kind_of(reply: str) -> str:
    """确认卡类型（过渡兜底：模型未给 plan 对象时由正则判卡）。"""
    if not reply:
        return ""
    if is_test_plan_confirm(reply):
        return "test"
    if is_portfolio_plan_confirm(reply):
        return "portfolio"
    if is_tag_plan_confirm(reply):
        return "tag"
    return ""


def _remember_plan(
    session_id: str,
    plan_obj: Optional[Dict[str, Any]],
    reply: str,
) -> None:
    """计划落 Task：结构化 plan 对象优先；过渡期卡片只抽「一句话」。"""
    sid = str(session_id or "").strip()
    if not sid:
        return
    line = ""
    if isinstance(plan_obj, dict) and plan_obj:
        line = str(plan_obj.get("one_liner") or "").strip()
    if not line:
        line = extract_plan_one_liner(reply)
    has_obj = isinstance(plan_obj, dict) and bool(plan_obj)
    if not line and not has_obj:
        return
    try:
        from core.modules.agent.core.infra.memory.task_memory import patch_task

        patch_task(
            sid,
            working_digest=line[:400] if line else None,
            plan=plan_obj if has_obj else None,
        )
    except Exception:
        return


def _stall_stop(
    session_id: str,
    reply: str,
    tools_seen: Sequence[Any],
    *,
    last_tool: str = "",
    label: str = "stall",
) -> Dict[str, Any]:
    _keep_awaiting_execute(session_id)
    _record_stall(session_id, last_tool=last_tool, label=label)
    return {"reply": reply, "tools_seen": tools_seen}


def _record_stall(
    session_id: str, *, last_tool: str = "", label: str = "stall"
) -> None:
    """停住收束：把断点（stage + 最后动作）写进 Task，下一轮免重探。"""
    sid = str(session_id or "").strip()
    if not sid:
        return
    try:
        from core.modules.agent.core.infra.memory.task_memory import (
            get_task,
            patch_task,
        )

        task = get_task(sid) or {}
        stage = str(task.get("stage") or "").strip()
        bits = []
        if stage:
            bits.append(f"stage={stage}")
        if str(last_tool or "").strip():
            bits.append(f"last_tool={last_tool}")
        if not bits:
            return
        patch_task(sid, milestone=f"{label}：" + "；".join(bits))
    except Exception:
        return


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


def _job_polling_suspend_reply() -> str:
    """后台作业仍在运行：有界轮询已到上限，交还话筒（非故障停摆）。"""
    return (
        "后台回测/扫描作业还在运行，结果尚未落盘，我先停在这里以免空耗额度。\n"
        "**作业完成后回复「执行」**，我会直接读取最新报告并汇报结果，"
        "不需要补充其他信息。"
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


def _tool_name_streak_key(tool: str, arguments: Dict[str, Any]) -> str:
    """同名连击键：带 action 的门面工具按 action 拆开。

    read_report 同理按 kind+layers+version_id 拆开——连续读多层报告
    （enum→price→portfolio…）是合法流水线，不得当游走误杀。
    """
    name = str(tool or "").strip()
    action = ""
    if isinstance(arguments, dict):
        action = str(arguments.get("action") or "").strip().lower()
    if action and (
        name.endswith("_ops")
        or name in {"strategy_ops", "tag_ops", "data_ext_ops", "post_process_ops"}
    ):
        return f"{name}:{action}"
    if name == "read_report" and isinstance(arguments, dict):
        kind = str(arguments.get("kind") or "").strip().lower()
        layers = arguments.get("layers")
        if isinstance(layers, list):
            layer_key = ",".join(
                sorted(str(x).strip() for x in layers if str(x).strip())
            )
        else:
            layer_key = ""
        version = str(arguments.get("version_id") or "").strip()
        parts = [p for p in (kind, layer_key, version) if p]
        if parts:
            return f"{name}:{':'.join(parts)}"
    return name


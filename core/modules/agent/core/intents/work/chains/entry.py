"""work 入口 chain：扫描借用 / 确认环；各支路经 invoke_allowed 调工具。"""

from __future__ import annotations

import re
from typing import Any, ClassVar, Dict, List, Mapping, Optional

from core.modules.agent.core.infra.loop.invoke import invoke_allowed
from core.modules.agent.core.infra.loop.step import ChainStep
from core.modules.agent.core.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)
from core.modules.agent.core.tools.tool_catalog import ToolCatalog


def _aside_turn(ctx: StepContext, text: str) -> bool:
    bill = ctx.billing if isinstance(ctx.billing, dict) else None
    if not bill:
        return False
    return str(bill.get("_aside") or "").strip() == str(text or "").strip()


def _path(ctx: StepContext, tag: str) -> list:
    return list(ctx.short.get("path") or []) + [tag]


def _scan_choose_strategy(choices: list[str]) -> str:
    """不知道扫哪条时，把本机全部策略交给用户选。"""
    if not choices:
        return "还没有可扫描的策略。先制定一条并跑通，再扫描。"
    return "请从本机策略里选一个或多个：" + "、".join(choices) + "。"


def _catalog(ctx: StepContext) -> ToolCatalog:
    cat = ctx.extras.get("catalog")
    return cat if isinstance(cat, ToolCatalog) else ToolCatalog()


def _stored_plan_patch(session_id: str) -> Dict[str, Any]:
    from core.modules.agent.core.infra.memory.task_memory import get_task

    task = get_task(session_id) or {}
    facts = task.get("facts") if isinstance(task.get("facts"), dict) else {}
    raw = facts.get("plan_patch")
    return dict(raw) if isinstance(raw, dict) else {}


def _remember_plan_patch(session_id: str, patch: Optional[Mapping[str, Any]]) -> None:
    from core.modules.agent.core.infra.memory.task_memory import patch_task

    if patch:
        patch_task(session_id, facts_updates={"plan_patch": dict(patch)})
    else:
        patch_task(session_id, facts_updates={"plan_patch": None})


def _emit_strategy_plan(
    chain: _WorkEntry,
    ctx: StepContext,
    plan_key: str,
    text: str,
    job: str,
    goal: str,
) -> StepResult:
    """把这句话收进设置，再出计划卡。草稿落盘；已有策略先记在任务上。"""
    from core.modules.agent.core.intents.work.confirm import (
        PENDING_PLAN_CONFIRM,
        begin_plan_confirm,
        strategy_plan_text,
    )
    from core.modules.agent.core.intents.work.strategy_plan import (
        absorb_plan_words,
        is_draft_key,
        plan_card,
    )

    prior = {} if is_draft_key(plan_key) else _stored_plan_patch(ctx.session_id)
    filled = absorb_plan_words(
        plan_key,
        text,
        provider_id=str(ctx.provider_id or ""),
        prior=prior,
    )
    plan_key = str(filled.get("key") or plan_key)
    if not filled.get("ok"):
        return StepResult(
            status="done",
            output=f"计划没能写成设置：{filled.get('error') or '请再试一次'}",
            summary="work/strategy_author → plan patch failed",
            short_patch={
                "intent": "work",
                "status": "done",
                "path": _path(ctx, "strategy_author"),
                "work_entry": chain.id,
            },
        )
    begin_plan_confirm(
        ctx.session_id,
        goal=goal,
        work_entry=chain.id,
        pending=PENDING_PLAN_CONFIRM,
        kind="strategy.ideate",
        strategy_key=plan_key,
        job=job,
    )
    ctx.extras["strategy_key"] = plan_key
    if is_draft_key(plan_key):
        _remember_plan_patch(ctx.session_id, None)
    else:
        _remember_plan_patch(ctx.session_id, filled.get("patch") or None)
    overlay = filled.get("settings") if isinstance(filled.get("settings"), dict) else None
    if is_draft_key(plan_key):
        card = plan_card(plan_key)
    else:
        card = plan_card(plan_key, settings=overlay)
    return StepResult(
        status="suspend",
        summary="work/strategy_author → plan card",
        short_patch={
            "intent": "work",
            "path": _path(ctx, "strategy_author"),
            "work_entry": chain.id,
            "blocked_confirm": True,
            "status": "suspend",
            "strategy_key": plan_key,
        },
        output=card or strategy_plan_text(goal, strategy_key=plan_key),
    )


def _bind_strategy_for_rerun(session_id: str, key: str, *, goal: str) -> None:
    """把已有策略 key 钉回当前任务，供 worker 的 presence / guided 步读取。"""
    from core.modules.agent.core.infra.memory.task_memory import (
        ensure_worker_task,
        get_task,
        patch_task,
    )

    raw = str(key or "").strip()
    if not raw:
        return
    try:
        cur = get_task(session_id)
        job = "price_factor"
        if cur and isinstance(cur.get("binding"), dict):
            job = str(cur["binding"].get("job") or "").strip() or job
        if cur and cur.get("status") in ("active", "blocked_confirm"):
            patch_task(
                session_id,
                kind="strategy.investigate",
                pending="",
                status="active",
                binding_updates={"strategy_key": raw, "job": job},
            )
            return
        ensure_worker_task(
            session_id,
            goal=goal or "继续当前策略",
            kind="strategy.investigate",
            binding_updates={"strategy_key": raw, "job": job},
        )
    except ValueError:
        return


def _run_revise_lane(
    step: ChainStep,
    ctx: StepContext,
    *,
    key: str,
    path_leaf: str,
) -> StepResult:
    """已执行策略：一次改规则决策，程序 validate 并开跑。不进开放 worker。"""
    from core.modules.agent.core.infra.memory.task_memory import get_task
    from core.modules.agent.core.intents.work.revise_chain import run_revise

    task = get_task(ctx.session_id)
    job = ""
    binding = task.get("binding") if isinstance(task, dict) else None
    if isinstance(binding, dict):
        job = str(binding.get("job") or "").strip()
    out = run_revise(
        session_id=ctx.session_id,
        key=key,
        user_text=str(ctx.user_text or ""),
        provider_id=str(ctx.provider_id or ""),
        job=job,
        billing=ctx.billing if isinstance(ctx.billing, dict) else None,
    )
    return StepResult(
        status="done",
        output=str(out.get("reply") or "").strip() or "没能改出一版条件。",
        summary=f"{step.id} · revise {path_leaf}",
        tools_seen=list(out.get("tools_seen") or []),
        short_patch={
            "intent": "work",
            "status": "done",
            "path": _path(ctx, path_leaf),
            "work_entry": step.id,
            "work_lane": "strategy",
            "work_kind": "revise",
        },
    )


def _running_strategy_reply(
    step: ChainStep,
    ctx: StepContext,
    *,
    key: str,
    path_leaf: str,
) -> StepResult:
    return StepResult(
        status="done",
        output=(
            f"策略 `{key}` 的作业还在跑。"
            "完成后回复「执行」看结果；要改条件等这轮结束再说。"
        ),
        summary=f"{step.id} · running {path_leaf}",
        short_patch={
            "intent": "work",
            "status": "done",
            "path": _path(ctx, path_leaf),
            "work_entry": step.id,
        },
    )


def _looks_like_strategy_goal(text: str) -> bool:
    raw = str(text or "").strip()
    if not raw:
        return False
    return bool(
        re.search(
            r"(策略|回测|均线|动量|金叉|假说|验证|写一个|帮我写|扫描机会)",
            raw,
        )
    )


def _run_worker_lane(
    step: ChainStep,
    ctx: StepContext,
    *,
    lane: str,
    kind: str,
    path_leaf: str,
    fresh_ideate: bool = False,
) -> StepResult:
    """确认后进入 LLM 工具环（``worker_loop``）。"""
    from core.modules.agent.core.infra.context.turn_messages import memory_messages
    from core.modules.agent.core.intents.work import worker_loop
    from core.modules.agent.core.intents.work.keys import (
        guess_strategy_key,
        guess_tag_key,
    )
    from core.modules.agent.core.intents.work_lanes import resolve_allowlist
    from core.modules.agent.core.policy.conf import (
        PIPELINE_MAX_STEPS,
        PRODUCT_PROVIDER_ID,
    )

    short = dict(ctx.short or {})
    catalog = _catalog(ctx)
    allow = resolve_allowlist(lane, kind)
    mem, _meta = memory_messages(ctx.session_id, lane="wide")
    text = str(ctx.user_text or "").strip()
    hints: List[str] = []
    sk = str(ctx.extras.get("strategy_key") or "").strip()
    if not sk and lane == "strategy":
        sk = guess_strategy_key(text)
    if sk:
        hints.append(f"策略 key：{sk}")
        if lane == "strategy":
            from core.modules.agent.core.intents.work.strategy_presence import (
                resolve_strategy_presence,
            )

            _key, exists = resolve_strategy_presence(sk)
            if _key:
                hints.append("目录已存在" if exists else "目录尚不存在")
    tk = str(ctx.extras.get("tag_key") or "").strip()
    if not tk and lane == "tag":
        tk = guess_tag_key(text)
    if tk:
        hints.append(f"标签 key：{tk}")
    job = str(ctx.extras.get("job") or "").strip()
    if job:
        hints.append(f"作业：{job}")
    if hints:
        text = (text + "\n（" + "；".join(hints) + "）").strip()
    out = worker_loop.run(
        catalog,
        text or path_leaf,
        memory=list(mem),
        max_steps=int(PIPELINE_MAX_STEPS),
        session_id=ctx.session_id,
        provider_id=str(ctx.provider_id or PRODUCT_PROVIDER_ID),
        billing=ctx.billing if isinstance(ctx.billing, dict) else None,
        allowed_tool_names=allow,
        work_lane=lane,
        work_kind=kind,
        pending_intent=str(ctx.extras.get("pending_intent") or "").strip(),
        fresh_ideate=fresh_ideate,
    )
    reply = str(out.get("reply") or "").strip() or str(
        getattr(step, "stub_line", "") or path_leaf
    )
    tools = list(out.get("tools_seen") or [])
    return StepResult(
        status="done",
        output=reply,
        summary=f"{step.id} · worker {lane}.{kind}",
        tools_seen=tools,
        short_patch={
            "intent": "work",
            "status": "done",
            "path": _path(ctx, path_leaf),
            "work_entry": step.id,
            "work_lane": lane,
            "work_kind": kind,
            "visited": short.get("visited"),
        },
    )


class _WorkEntry(ChainStep):
    kind: ClassVar[StepKind] = "chain"
    stub_line: ClassVar[str] = "（work 骨架）已进入该支路；执行链待接线。"

    def decide_policy(self) -> DecidePolicy:
        return "fixed"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": []}

    def run(self, ctx: StepContext) -> StepResult:
        return StepResult(
            status="done",
            output=self.stub_line,
            summary=self.id,
            short_patch={
                "intent": "work",
                "status": "done",
                "path": _path(ctx, self.id.split("/", 1)[-1]),
                "work_entry": self.id,
            },
        )


class WorkScanChain(_WorkEntry):
    """有确切策略则按演示/严格模式往下走；没有则列出全部策略让用户选。"""

    id: ClassVar[str] = "work/scan"
    stub_line: ClassVar[str] = "（work/scan）扫描入口。"

    def tool_policy(self) -> Mapping[str, object]:
        return {
            "include": [
                "check_scan_readiness",
                "check_data_freshness",
                "list_data_sources",
                "list_strategy_summaries",
            ]
        }

    def run(self, ctx: StepContext) -> StepResult:
        from core.modules.agent.core.intents.work.strategy_presence import (
            all_strategy_choice_labels,
            resolve_scan_strategy_keys,
            scan_choice,
        )

        short = dict(ctx.short or {})
        keys = resolve_scan_strategy_keys(
            explicit=str(ctx.extras.get("strategy_key") or ctx.short.get("strategy_key") or ""),
            session_id=str(ctx.session_id or ""),
            user_text=str(ctx.user_text or ""),
        )
        if not keys:
            return StepResult(
                status="done",
                output=_scan_choose_strategy(all_strategy_choice_labels()),
                summary="work/scan → choose strategy",
                short_patch={
                    "intent": "work",
                    "status": "done",
                    "path": _path(ctx, "scan"),
                    "work_entry": self.id,
                    "visited": short.get("visited"),
                },
            )
        demo, reason = scan_choice()
        if reason:
            return StepResult(
                status="done",
                output=reason,
                summary="work/scan refused",
                short_patch={
                    "intent": "work",
                    "status": "done",
                    "path": _path(ctx, "scan"),
                    "work_entry": self.id,
                    "strategy_key": ",".join(keys),
                    "scan_demo": demo,
                    "visited": short.get("visited"),
                },
            )
        return StepResult(
            status="continue",
            next="work/scan_exec",
            summary="work/scan → scan_exec",
            short_patch={
                "intent": "work",
                "path": _path(ctx, "scan"),
                "work_entry": self.id,
                "strategy_key": ",".join(keys),
                "scan_demo": demo,
                "visited": short.get("visited"),
            },
        )


class WorkScanExecChain(_WorkEntry):
    id: ClassVar[str] = "work/scan_exec"
    stub_line: ClassVar[str] = "（work/scan）执行扫描。"

    def tool_policy(self) -> Mapping[str, object]:
        return {
            "include": [
                "check_scan_readiness",
                "start_strategy_job",
                "read_progress",
                "list_strategy_summaries",
            ]
        }

    def run(self, ctx: StepContext) -> StepResult:
        from core.modules.agent.core.intents.work.strategy_presence import (
            all_strategy_choice_labels,
            resolve_scan_strategy_keys,
            scan_anchor_date,
            explain_scan_block,
            scan_choice,
        )

        short = dict(ctx.short or {})
        keys = resolve_scan_strategy_keys(
            explicit=str(ctx.extras.get("strategy_key") or ctx.short.get("strategy_key") or ""),
            session_id=str(ctx.session_id or ""),
            user_text=str(ctx.user_text or ""),
        )
        if not keys:
            return StepResult(
                status="done",
                output=_scan_choose_strategy(all_strategy_choice_labels()),
                summary="work/scan_exec missing key",
                short_patch={
                    "intent": "work",
                    "status": "done",
                    "path": _path(ctx, "scan_exec"),
                    "work_entry": self.id,
                    "visited": short.get("visited"),
                },
            )
        if "scan_demo" in short:
            demo = bool(short.get("scan_demo"))
        else:
            demo, _ = scan_choice()
        reason = explain_scan_block(demo)
        if reason:
            return StepResult(
                status="done",
                output=reason,
                summary="work/scan_exec refused",
                short_patch={
                    "intent": "work",
                    "status": "done",
                    "path": _path(ctx, "scan_exec"),
                    "work_entry": self.id,
                    "strategy_key": ",".join(keys),
                    "scan_demo": demo,
                    "visited": short.get("visited"),
                },
            )
        catalog = _catalog(ctx)
        lines: list[str] = []
        if demo:
            day = scan_anchor_date(demo=True)
            lines.append(
                f"当前是演示模式，扫描使用的数据日是 {day}。"
                if day
                else "当前是演示模式，扫描使用本地已有数据的截止日。"
            )
        for key in keys:
            args: Dict[str, object] = {"job": "scan", "key": key}
            if demo:
                args["demo"] = True
            out = invoke_allowed(
                self, catalog, "start_strategy_job", args, short=short
            )
            res = out.get("result") or {}
            if out.get("ok"):
                lines.append(
                    str(
                        res.get("message")
                        or res.get("task_id")
                        or res.get("job_id")
                        or f"已启动 {key} 的扫描。"
                    )
                )
            else:
                lines.append(
                    f"{key} 扫描未能启动：{out.get('error') or res.get('error') or '请确认策略'}。"
                )
        return StepResult(
            status="done",
            output="\n".join(lines),
            summary="work/scan_exec",
            short_patch={
                "intent": "work",
                "status": "done",
                "path": _path(ctx, "scan_exec"),
                "work_entry": self.id,
                "visited": short.get("visited"),
            },
        )


class WorkStrategyAuthorChain(_WorkEntry):
    id: ClassVar[str] = "work/strategy_author"
    stub_line: ClassVar[str] = "（work/strategy·制定）"

    def tool_policy(self) -> Mapping[str, object]:
        from core.modules.agent.core.intents.work_lanes import resolve_allowlist

        return {"include": sorted(resolve_allowlist("strategy", "investigate"))}

    def run(self, ctx: StepContext) -> StepResult:
        from core.modules.agent.core.intents.work.confirm import finish_plan_confirm
        from core.modules.agent.core.nav.patterns import (
            correction_symbol_hint,
            is_bare_symbol_probe,
            is_name_correction,
            is_resume_utterance,
        )

        text = str(ctx.user_text or "").strip()
        if _aside_turn(ctx, text):
            from core.modules.agent.core.intents.work.confirm import release_pending_plan

            release_pending_plan(ctx.session_id)
            return StepResult(
                status="handoff",
                handoff_intent="explain",
                summary="work/strategy_author → aside",
                short_patch={
                    "intent": "work",
                    "path": _path(ctx, "strategy_author"),
                    "work_entry": self.id,
                },
                output="",
            )
        # 「继续」是 resume，不是票名；勿交 search（resume→work 后 user_text 仍是续跑口令）
        # 纠错票名误进 work：交回 search，禁止用「抱歉，深科技」当测试计划
        if (
            not is_resume_utterance(text)
            and (is_name_correction(text) or is_bare_symbol_probe(text))
        ):
            hint = correction_symbol_hint(text) or text
            return StepResult(
                status="handoff",
                handoff_intent="search",
                summary="work/strategy_author → handoff search (name correction)",
                short_patch={
                    "intent": "work",
                    "path": _path(ctx, "strategy_author"),
                    "work_entry": self.id,
                    "symbol_hint": hint,
                    "handoff_reason": "name_correction",
                },
                output="",
            )

        confirmed = bool(ctx.extras.get("confirmed"))
        skip = bool(ctx.extras.get("skip_confirm"))
        intent = str(ctx.extras.get("pending_intent") or "").strip().lower()
        if intent == "abort" or ctx.extras.get("pending_abort"):
            from core.modules.agent.core.intents.work.strategy_plan import discard_draft
            from core.modules.agent.core.intents.work.strategy_presence import (
                bound_strategy_key,
            )

            discard_draft(
                str(ctx.extras.get("strategy_key") or "").strip()
                or bound_strategy_key(ctx.session_id)
            )
            _remember_plan_patch(ctx.session_id, None)
            finish_plan_confirm(ctx.session_id)
            return StepResult(
                status="done",
                output="好的，已取消本轮计划。需要时再说一声即可。",
                summary="work/strategy_author → abort",
                short_patch={
                    "intent": "work",
                    "status": "done",
                    "path": _path(ctx, "strategy_author"),
                    "work_entry": self.id,
                    "pending_abort": True,
                },
            )
        # 换话题：计划不再挂着，这句话交给原来的问答
        if intent == "aside" or ctx.extras.get("pending_aside"):
            from core.modules.agent.core.intents.work.confirm import release_pending_plan

            release_pending_plan(ctx.session_id)
            return StepResult(
                status="handoff",
                handoff_intent="explain",
                summary="work/strategy_author → aside",
                short_patch={
                    "intent": "work",
                    "path": _path(ctx, "strategy_author"),
                    "work_entry": self.id,
                },
                output="",
            )
        # 追问计划本身：回答问题，不要再出一遍计划卡
        if intent == "clarify" or ctx.extras.get("pending_clarify"):
            return StepResult(
                status="handoff",
                handoff_intent="explain",
                summary="work/strategy_author → clarify",
                short_patch={
                    "intent": "work",
                    "path": _path(ctx, "strategy_author"),
                    "work_entry": self.id,
                    "blocked_confirm": True,
                    "status": "suspend",
                },
                output="",
            )
        # 待确认下改条件：写进当前这份设置，再出一次计划卡
        if intent == "revise" or ctx.extras.get("pending_revise"):
            from core.modules.agent.core.intents.work.strategy_plan import strategy_folder
            from core.modules.agent.core.intents.work.strategy_presence import (
                bound_strategy_key,
            )

            bound = (
                str(ctx.extras.get("strategy_key") or "").strip()
                or bound_strategy_key(ctx.session_id)
            )
            if bound and strategy_folder(bound) is not None:
                job = str(ctx.extras.get("job") or "price_factor").strip()
                goal = text if _looks_like_strategy_goal(text) else "制定并回测策略"
                return _emit_strategy_plan(self, ctx, bound, text, job, goal)
        # 显式 await、或尚未确认且未跳过 → 出计划卡
        need_plan = (not confirmed and not skip) or bool(
            ctx.extras.get("await_confirm")
        )
        if need_plan and not confirmed:
            from core.modules.agent.core.intents.work.keys import guess_strategy_key
            from core.modules.agent.core.intents.work.strategy_presence import (
                REVISE_STAGES,
                executed_strategy,
            )

            # 管线已跑过：改条件走封闭链，不进开放 worker 自己找文件
            executed, stage = executed_strategy(ctx.session_id)
            if executed:
                _bind_strategy_for_rerun(ctx.session_id, executed, goal=text)
                ctx.extras["strategy_key"] = executed
                if stage == "running":
                    return _running_strategy_reply(
                        self, ctx, key=executed, path_leaf="strategy_author"
                    )
                if stage in REVISE_STAGES:
                    return _run_revise_lane(
                        self, ctx, key=executed, path_leaf="strategy_author"
                    )

            from core.modules.agent.core.intents.work.strategy_plan import (
                plan_card,
                strategy_folder,
            )
            from core.modules.agent.core.intents.work.strategy_presence import (
                bound_strategy_key,
            )

            # 接着问刚才那份：出已有计划卡，不另开空白草稿，也不把这句话写进入场
            if ctx.short.get("continues"):
                previous = bound_strategy_key(ctx.session_id)
                if previous and strategy_folder(previous) is not None:
                    card = plan_card(previous)
                    if card:
                        ctx.extras["strategy_key"] = previous
                        return StepResult(
                            status="suspend",
                            summary="work/strategy_author → recall plan",
                            short_patch={
                                "intent": "work",
                                "path": _path(ctx, "strategy_author"),
                                "work_entry": self.id,
                                "blocked_confirm": True,
                                "status": "suspend",
                                "strategy_key": previous,
                            },
                            output=card,
                        )

            key = str(ctx.extras.get("strategy_key") or "").strip()
            if not key:
                key = guess_strategy_key(text)
            job = str(ctx.extras.get("job") or "price_factor").strip()
            goal = text if _looks_like_strategy_goal(text) else "制定并回测策略"
            from core.modules.agent.core.intents.work.strategy_plan import (
                discard_draft,
                is_draft_key,
                open_draft,
                strategy_folder,
            )
            from core.modules.agent.core.intents.work.strategy_presence import (
                bound_strategy_key,
            )

            plan_key = key
            if not (plan_key and strategy_folder(plan_key) is not None and not is_draft_key(plan_key)):
                if is_draft_key(key) and strategy_folder(key) is not None:
                    plan_key = key
                else:
                    previous = bound_strategy_key(ctx.session_id)
                    if is_draft_key(previous):
                        discard_draft(previous)
                    created = open_draft(key)
                    if not created.get("ok"):
                        return StepResult(
                            status="done",
                            output=f"计划没能写成设置：{created.get('error') or '请再试一次'}",
                            summary="work/strategy_author → draft failed",
                            short_patch={
                                "intent": "work",
                                "status": "done",
                                "path": _path(ctx, "strategy_author"),
                                "work_entry": self.id,
                            },
                        )
                    plan_key = str(created.get("key") or "")
            return _emit_strategy_plan(self, ctx, plan_key, text, job, goal)

        from core.modules.agent.core.intents.work.strategy_plan import (
            apply_plan_patch,
            is_draft_key,
            promote_draft,
            sweep_other_drafts,
        )
        from core.modules.agent.core.intents.work.strategy_presence import (
            bound_strategy_key,
        )

        plan_key = str(ctx.extras.get("strategy_key") or "").strip() or bound_strategy_key(
            ctx.session_id
        )
        from core.modules.agent.core.intents.work.strategy_plan import trade_logic_gap

        gap = trade_logic_gap(plan_key)
        if gap:
            return StepResult(
                status="suspend",
                output=gap,
                summary="work/strategy_author → no trade logic",
                short_patch={
                    "intent": "work",
                    "path": _path(ctx, "strategy_author"),
                    "work_entry": self.id,
                    "blocked_confirm": True,
                    "status": "suspend",
                    "strategy_key": plan_key,
                },
            )
        if is_draft_key(plan_key):
            from core.modules.agent.core.intents.work.strategy_plan import ensure_named_draft

            plan_key = ensure_named_draft(
                plan_key, provider_id=str(ctx.provider_id or "")
            )
            promoted = promote_draft(plan_key)
            if not promoted.get("ok"):
                return StepResult(
                    status="suspend",
                    output=str(promoted.get("error") or "草稿还不能开跑"),
                    summary="work/strategy_author → promote failed",
                    short_patch={
                        "intent": "work",
                        "path": _path(ctx, "strategy_author"),
                        "work_entry": self.id,
                        "blocked_confirm": True,
                        "status": "suspend",
                    },
                )
            plan_key = str(promoted.get("key") or plan_key)
            sweep_other_drafts()
            ctx.extras["strategy_key"] = plan_key
        else:
            proposal = _stored_plan_patch(ctx.session_id)
            if proposal:
                applied = apply_plan_patch(plan_key, proposal)
                if not applied.get("ok"):
                    return StepResult(
                        status="suspend",
                        output=str(applied.get("error") or "改动还没写进设置"),
                        summary="work/strategy_author → patch failed",
                        short_patch={
                            "intent": "work",
                            "path": _path(ctx, "strategy_author"),
                            "work_entry": self.id,
                            "blocked_confirm": True,
                            "status": "suspend",
                        },
                    )
        _remember_plan_patch(ctx.session_id, None)
        finish_plan_confirm(ctx.session_id)
        return _run_worker_lane(
            self,
            ctx,
            lane="strategy",
            kind="investigate",
            path_leaf="strategy_author",
        )


class WorkStrategyImproveChain(_WorkEntry):
    id: ClassVar[str] = "work/strategy_improve"
    stub_line: ClassVar[str] = "（work/strategy·改进）"

    def tool_policy(self) -> Mapping[str, object]:
        return {
            "include": [
                "strategy_ops",
                "start_strategy_job",
                "read_report",
                "list_strategy_summaries",
            ]
        }

    def run(self, ctx: StepContext) -> StepResult:
        from core.modules.agent.core.intents.work.strategy_presence import (
            REVISE_STAGES,
            bound_strategy_key,
            executed_strategy,
        )

        text = str(ctx.user_text or "")
        key = str(ctx.extras.get("strategy_key") or "").strip() or bound_strategy_key(
            ctx.session_id
        )
        if not key:
            return StepResult(
                status="done",
                output=(
                    "要改进策略，需要先确定是哪一条。"
                    "请回复策略名，或先把策略跑完再改进。"
                ),
                summary="work/strategy_improve → missing key",
                short_patch={
                    "intent": "work",
                    "status": "done",
                    "path": _path(ctx, "strategy_improve"),
                    "work_entry": self.id,
                },
            )
        _bind_strategy_for_rerun(ctx.session_id, key, goal=text)
        ctx.extras["strategy_key"] = key
        executed, stage = executed_strategy(ctx.session_id)
        if executed == key and stage == "running":
            return _running_strategy_reply(
                self, ctx, key=key, path_leaf="strategy_improve"
            )
        if executed == key and stage in REVISE_STAGES:
            return _run_revise_lane(
                self, ctx, key=key, path_leaf="strategy_improve"
            )
        ctx.user_text = (
            text
            + f"\n（系统：当前策略 `{key}`。"
            "按用户这句做：改条件就 patch 后重跑；归因或滚动才启动对应作业。"
            "不要新建目录。）"
        )
        return _run_worker_lane(
            self,
            ctx,
            lane="strategy",
            kind="investigate",
            path_leaf="strategy_improve",
        )


class WorkTagCreateChain(_WorkEntry):
    id: ClassVar[str] = "work/tag_create"
    stub_line: ClassVar[str] = "（work/tag·新）"

    def tool_policy(self) -> Mapping[str, object]:
        from core.modules.agent.core.intents.work_lanes import resolve_allowlist

        return {"include": sorted(resolve_allowlist("tag", "author"))}

    def run(self, ctx: StepContext) -> StepResult:
        from core.modules.agent.core.infra.memory.session_store import (
            PENDING_TAG_PLAN_CONFIRM,
        )
        from core.modules.agent.core.intents.work.confirm import (
            begin_plan_confirm,
            finish_plan_confirm,
            tag_plan_text,
        )

        confirmed = bool(ctx.extras.get("confirmed"))
        skip = bool(ctx.extras.get("skip_confirm"))
        intent = str(ctx.extras.get("pending_intent") or "").strip().lower()
        if intent == "abort" or ctx.extras.get("pending_abort"):
            finish_plan_confirm(ctx.session_id)
            return StepResult(
                status="done",
                output="好的，已取消本轮标签计划。需要时再说一声即可。",
                summary="work/tag_create → abort",
                short_patch={
                    "intent": "work",
                    "status": "done",
                    "path": _path(ctx, "tag_create"),
                    "work_entry": self.id,
                    "pending_abort": True,
                },
            )
        if intent in {"clarify", "revise"} or ctx.extras.get("pending_clarify") or ctx.extras.get(
            "pending_revise"
        ):
            return _run_worker_lane(
                self,
                ctx,
                lane="tag",
                kind="ideate",
                path_leaf="tag_create",
            )
        need_plan = (not confirmed and not skip) or bool(
            ctx.extras.get("await_confirm")
        )
        if need_plan and not confirmed:
            from core.modules.agent.core.intents.work.keys import guess_tag_key

            key = str(ctx.extras.get("tag_key") or "").strip()
            if not key:
                key = guess_tag_key(str(ctx.user_text or ""))
            begin_plan_confirm(
                ctx.session_id,
                goal=str(ctx.user_text or ""),
                work_entry=self.id,
                pending=PENDING_TAG_PLAN_CONFIRM,
                kind="tag.ideate",
                tag_key=key,
            )
            if str(ctx.provider_id or "").strip():
                return _run_worker_lane(
                    self,
                    ctx,
                    lane="tag",
                    kind="ideate",
                    path_leaf="tag_create",
                    fresh_ideate=True,
                )
            return StepResult(
                status="suspend",
                summary="work/tag_create → blocked_confirm",
                short_patch={
                    "intent": "work",
                    "path": _path(ctx, "tag_create"),
                    "work_entry": self.id,
                    "blocked_confirm": True,
                    "status": "suspend",
                },
                output=tag_plan_text(str(ctx.user_text or ""), tag_key=key),
            )

        finish_plan_confirm(ctx.session_id)
        return _run_worker_lane(
            self,
            ctx,
            lane="tag",
            kind="author",
            path_leaf="tag_create",
        )


class WorkTagUpdateChain(_WorkEntry):
    id: ClassVar[str] = "work/tag_update"
    stub_line: ClassVar[str] = "（work/tag·更新）"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": ["tag_ops", "list_tag_summaries"]}

    def run(self, ctx: StepContext) -> StepResult:
        if ctx.extras.get("need_update") is False:
            return StepResult(
                status="done",
                output="标签已是最新，无需更新。",
                summary="work/tag_update → already_fresh",
                short_patch={
                    "intent": "work",
                    "status": "done",
                    "path": _path(ctx, "tag_update"),
                    "work_entry": self.id,
                    "already_fresh": True,
                },
            )
        short = dict(ctx.short or {})
        catalog = _catalog(ctx)
        key = str(ctx.extras.get("tag_key") or "").strip()
        args: Dict[str, object] = {"action": "start"}
        if key:
            args["key"] = key
        out = invoke_allowed(self, catalog, "tag_ops", args, short=short)
        res = out.get("result") or {}
        msg = str(
            res.get("message")
            or res.get("job_id")
            or (
                "标签更新已启动。"
                if out.get("ok")
                else f"标签更新未启动：{out.get('error') or res.get('error')}"
            )
        )
        return StepResult(
            status="done",
            output=msg,
            summary="work/tag_update",
            short_patch={
                "intent": "work",
                "status": "done",
                "path": _path(ctx, "tag_update"),
                "work_entry": self.id,
                "visited": short.get("visited"),
            },
        )


class WorkDataRenewChain(_WorkEntry):
    id: ClassVar[str] = "work/data_renew"
    stub_line: ClassVar[str] = "（work/data·更新）续期执行骨架。"

    def tool_policy(self) -> Mapping[str, object]:
        return {
            "include": [
                "check_data_freshness",
                "list_data_sources",
                "start_data_renew",
                "read_renew_progress",
            ]
        }

    def run(self, ctx: StepContext) -> StepResult:
        if ctx.extras.get("need_update") is False:
            return StepResult(
                status="done",
                output="数据已经是最新。",
                summary="work/data_renew → already_fresh",
                short_patch={
                    "intent": "work",
                    "status": "done",
                    "path": _path(ctx, "data_renew"),
                    "already_fresh": True,
                },
            )
        if ctx.extras.get("perms_ok") is False:
            return StepResult(
                status="done",
                output="更新需要会员权限或自定义数据源配置。",
                summary="work/data_renew → no_perms",
                short_patch={
                    "intent": "work",
                    "status": "done",
                    "path": _path(ctx, "data_renew"),
                    "no_perms": True,
                },
            )

        short = dict(ctx.short or {})
        catalog = _catalog(ctx)
        fresh = invoke_allowed(
            self, catalog, "check_data_freshness", {}, short=short
        )
        fresh_res = fresh.get("result") or {}
        needs = bool(fresh_res.get("stale") or fresh_res.get("need_renew"))
        if ctx.extras.get("need_update") is True:
            needs = True
        if not needs and fresh.get("ok"):
            return_to = str(ctx.short.get("return_to") or "").strip()
            if return_to:
                return StepResult(
                    status="continue",
                    next=return_to,
                    summary=f"work/data_renew → return {return_to}",
                    short_patch={
                        "intent": "work",
                        "path": _path(ctx, "data_renew"),
                        "work_entry": self.id,
                        "return_to": None,
                        "borrow_done": "data_renew",
                        "visited": short.get("visited"),
                    },
                )
            return StepResult(
                status="done",
                output="数据新鲜度检查通过，暂不需要续期。",
                summary="work/data_renew → fresh",
                short_patch={
                    "intent": "work",
                    "status": "done",
                    "path": _path(ctx, "data_renew"),
                    "already_fresh": True,
                    "visited": short.get("visited"),
                },
            )

        started = invoke_allowed(
            self, catalog, "start_data_renew", {}, short=short
        )
        res = started.get("result") or {}
        if started.get("ok"):
            msg = str(
                res.get("message")
                or res.get("job_id")
                or "已启动数据续期。"
            )
            pending = str(short.get("strategy_key") or "").strip()
            if pending and str(short.get("return_to") or "") == "work/scan_exec":
                msg = (
                    f"严格模式需要最新数据，当前还不是。{msg}"
                    f" 更新完成后回复继续，将扫描 {pending}。"
                )
        else:
            msg = (
                f"尝试续期未成功：{started.get('error') or res.get('error') or '未知错误'}。"
                "您也可以检查数据源配置后再试。"
            )
        return StepResult(
            status="done",
            output=msg,
            summary="work/data_renew → start",
            short_patch={
                "intent": "work",
                "status": "done",
                "path": _path(ctx, "data_renew"),
                "work_entry": self.id,
                "visited": short.get("visited"),
                "renew_result": res if isinstance(res, dict) else {},
            },
        )


class WorkDataLookupChain(_WorkEntry):
    id: ClassVar[str] = "work/data_lookup"
    stub_line: ClassVar[str] = "（work/data·查找）本地汇报骨架。"

    def tool_policy(self) -> Mapping[str, object]:
        return {
            "include": [
                "list_data_tables",
                "list_data_sources",
                "check_data_freshness",
                "list_dir",
            ]
        }

    def run(self, ctx: StepContext) -> StepResult:
        if ctx.extras.get("local_hit") is False:
            return StepResult(
                status="handoff",
                handoff_intent="search",
                summary="work/data_lookup → handoff search",
                short_patch={
                    "intent": "work",
                    "path": _path(ctx, "data_lookup"),
                    "misroute_from": "work",
                    "work_entry": self.id,
                },
            )

        short = dict(ctx.short or {})
        catalog = _catalog(ctx)
        tables = invoke_allowed(
            self, catalog, "list_data_tables", {}, short=short
        )
        sources = invoke_allowed(
            self, catalog, "list_data_sources", {}, short=short
        )
        t_res = tables.get("result") or {}
        s_res = sources.get("result") or {}
        table_items = (
            t_res.get("tables") or t_res.get("items") or t_res.get("keys") or []
        )
        source_items = s_res.get("sources") or s_res.get("items") or []
        hit = bool(table_items or source_items)
        if ctx.extras.get("local_hit") is True:
            hit = True
        if not hit and ctx.extras.get("local_hit") is None:
            return StepResult(
                status="handoff",
                handoff_intent="search",
                summary="work/data_lookup → handoff search (empty)",
                short_patch={
                    "intent": "work",
                    "path": _path(ctx, "data_lookup"),
                    "misroute_from": "work",
                    "work_entry": self.id,
                    "visited": short.get("visited"),
                },
            )

        lines: List[str] = ["本机数据探查结果："]
        if table_items:
            lines.append(f"- 表：{len(table_items)} 项（展示前 5）")
            for item in list(table_items)[:5]:
                name = item.get("name") if isinstance(item, dict) else item
                lines.append(f"  · {name}")
        if source_items:
            lines.append(f"- 数据源：{len(source_items)} 项（展示前 5）")
            for item in list(source_items)[:5]:
                name = item.get("name") if isinstance(item, dict) else item
                lines.append(f"  · {name}")
        if len(lines) == 1:
            lines.append("- （有命中标记，但列表为空摘要。）")

        return StepResult(
            status="done",
            output="\n".join(lines),
            summary="work/data_lookup → report",
            short_patch={
                "intent": "work",
                "status": "done",
                "path": _path(ctx, "data_lookup"),
                "work_entry": self.id,
                "visited": short.get("visited"),
                "local_hit": True,
            },
        )


class WorkDataContractChain(_WorkEntry):
    id: ClassVar[str] = "work/data_contract"
    stub_line: ClassVar[str] = "（work/data·契约）"

    def tool_policy(self) -> Mapping[str, object]:
        return {
            "include": [
                "list_data_sources",
                "list_data_tables",
                "check_data_freshness",
            ]
        }

    def run(self, ctx: StepContext) -> StepResult:
        if ctx.extras.get("need_slots"):
            return StepResult(
                status="suspend",
                summary="work/data_contract → ask_clarify",
                short_patch={
                    "intent": "work",
                    "path": _path(ctx, "data_contract"),
                    "work_entry": self.id,
                    "blocked_confirm": True,
                    "status": "suspend",
                },
                output="请补充契约键 / 存储等信息。",
            )
        short = dict(ctx.short or {})
        catalog = _catalog(ctx)
        src = invoke_allowed(
            self, catalog, "list_data_sources", {}, short=short
        )
        tbl = invoke_allowed(
            self, catalog, "list_data_tables", {}, short=short
        )
        lines = ["数据契约现状："]
        if src.get("ok"):
            s_res = src.get("result") or {}
            n = int(
                s_res.get("count")
                or len(s_res.get("sources") or s_res.get("items") or [])
            )
            lines.append(f"- 数据源：{n} 个")
        else:
            lines.append(f"- 数据源：不可用（{src.get('error')}）")
        if tbl.get("ok"):
            t_res = tbl.get("result") or {}
            n = int(
                t_res.get("count")
                or len(
                    t_res.get("keys")
                    or t_res.get("tables")
                    or t_res.get("items")
                    or []
                )
            )
            lines.append(f"- 表/契约：{n} 个")
        else:
            lines.append(f"- 表：不可用（{tbl.get('error')}）")
        return StepResult(
            status="done",
            output="\n".join(lines),
            summary="work/data_contract",
            short_patch={
                "intent": "work",
                "status": "done",
                "path": _path(ctx, "data_contract"),
                "work_entry": self.id,
                "visited": short.get("visited"),
            },
        )


class WorkAnalyzeChain(_WorkEntry):
    id: ClassVar[str] = "work/analyze"
    stub_line: ClassVar[str] = "（work/analyze）"

    def tool_policy(self) -> Mapping[str, object]:
        return {
            "include": [
                "series_ops",
                "list_series_relations",
                "list_data_tables",
                "read_progress",
            ]
        }

    def run(self, ctx: StepContext) -> StepResult:
        short = dict(ctx.short or {})
        catalog = _catalog(ctx)
        series_key = str(ctx.extras.get("series_key") or "").strip()
        if series_key:
            out = invoke_allowed(
                self,
                catalog,
                "series_ops",
                {"action": "validate", "key": series_key},
                short=short,
            )
            res = out.get("result") or {}
            msg = str(
                res.get("message")
                or (
                    f"序列 {series_key} 校验完成。"
                    if out.get("ok")
                    else f"序列校验失败：{out.get('error') or res.get('error')}"
                )
            )
        else:
            out = invoke_allowed(
                self, catalog, "list_series_relations", {}, short=short
            )
            res = out.get("result") or {}
            items = (
                res.get("items")
                or res.get("summaries")
                or res.get("relations")
                or []
            )
            if out.get("ok"):
                msg = f"可分析序列关系 {len(items)} 个；请指定 series_key 做校验/关联。"
            else:
                msg = f"列出序列失败：{out.get('error') or res.get('error')}"
        return StepResult(
            status="done",
            output=msg,
            summary="work/analyze",
            short_patch={
                "intent": "work",
                "status": "done",
                "path": _path(ctx, "analyze"),
                "work_entry": self.id,
                "visited": short.get("visited"),
            },
        )


class WorkPostAdapterChain(_WorkEntry):
    id: ClassVar[str] = "work/post_adapter"
    stub_line: ClassVar[str] = "（work/后处理·adapter）"

    def tool_policy(self) -> Mapping[str, object]:
        return {
            "include": [
                "list_post_process_adapters",
                "post_process_ops",
            ]
        }

    def run(self, ctx: StepContext) -> StepResult:
        short = dict(ctx.short or {})
        catalog = _catalog(ctx)
        out = invoke_allowed(
            self, catalog, "list_post_process_adapters", {}, short=short
        )
        res = out.get("result") or {}
        items = res.get("items") or res.get("summaries") or res.get("adapters") or []
        if out.get("ok"):
            msg = f"后处理 adapter {len(items)} 个；调试/写代码请指定 adapter 后用 post_process_ops。"
        else:
            msg = f"列出 adapter 失败：{out.get('error') or res.get('error')}"
        return StepResult(
            status="done",
            output=msg,
            summary="work/post_adapter",
            short_patch={
                "intent": "work",
                "status": "done",
                "path": _path(ctx, "post_adapter"),
                "work_entry": self.id,
                "visited": short.get("visited"),
            },
        )


class WorkPostOrchestrateChain(_WorkEntry):
    id: ClassVar[str] = "work/post_orchestrate"
    stub_line: ClassVar[str] = "（work/后处理·编排）"

    def tool_policy(self) -> Mapping[str, object]:
        return {
            "include": [
                "post_process_ops",
                "list_post_process_adapters",
                "read_progress",
            ]
        }

    def run(self, ctx: StepContext) -> StepResult:
        if ctx.extras.get("await_confirm", True) and not ctx.extras.get(
            "confirmed"
        ):
            return StepResult(
                status="suspend",
                summary="work/post_orchestrate → blocked_confirm",
                short_patch={
                    "intent": "work",
                    "path": _path(ctx, "post_orchestrate"),
                    "work_entry": self.id,
                    "blocked_confirm": True,
                    "status": "suspend",
                },
                output="请确认后处理编排计划后再执行。",
            )
        short = dict(ctx.short or {})
        catalog = _catalog(ctx)
        resource = str(ctx.extras.get("post_resource") or "control").strip()
        action = str(ctx.extras.get("post_action") or "get_run").strip()
        key = str(ctx.extras.get("adapter_key") or "").strip()
        args: Dict[str, object] = {"resource": resource, "action": action}
        if key:
            if resource == "adapter":
                args["name"] = key
            elif resource == "processor":
                args["key"] = key
            elif resource == "control" and action == "run":
                args["processor_key"] = key
        out = invoke_allowed(
            self, catalog, "post_process_ops", args, short=short
        )
        res = out.get("result") or {}
        msg = str(
            res.get("message")
            or (
                f"后处理 {action} 完成。"
                if out.get("ok")
                else f"后处理未执行：{out.get('error') or res.get('error')}"
            )
        )
        return StepResult(
            status="done",
            output=msg,
            summary="work/post_orchestrate",
            short_patch={
                "intent": "work",
                "status": "done",
                "path": _path(ctx, "post_orchestrate"),
                "work_entry": self.id,
                "visited": short.get("visited"),
            },
        )


class WorkGeneralChain(_WorkEntry):
    id: ClassVar[str] = "work/general"
    stub_line: ClassVar[str] = "（work/通用）启停/导入导出 执行骨架。"

    def tool_policy(self) -> Mapping[str, object]:
        return {
            "include": [
                "strategy_ops",
                "list_strategy_summaries",
                "list_custom_modules",
                "set_module_enabled",
                "export_strategy_package",
                "preview_disable_module",
            ]
        }

    def run(self, ctx: StepContext) -> StepResult:
        short = dict(ctx.short or {})
        catalog = _catalog(ctx)
        text = str(ctx.user_text or "")
        lines: List[str] = []

        if re.search(r"校验", text):
            out = invoke_allowed(
                self,
                catalog,
                "strategy_ops",
                {"action": "validate"},
                short=short,
            )
            res = out.get("result") or {}
            if out.get("denied"):
                lines.append("校验工具被闸拒绝。")
            elif out.get("ok"):
                lines.append(
                    str(res.get("message") or res.get("summary") or "策略校验已完成。")
                )
            else:
                lines.append(
                    f"校验未通过：{out.get('error') or res.get('error') or '未知错误'}"
                )
        elif re.search(r"启用|停用|打开|关闭", text):
            enable = bool(re.search(r"启用|打开", text))
            out = invoke_allowed(
                self,
                catalog,
                "set_module_enabled",
                {"enabled": enable},
                short=short,
            )
            res = out.get("result") or {}
            if out.get("ok"):
                lines.append(
                    str(res.get("message") or ("已启用。" if enable else "已停用。"))
                )
            else:
                # 缺模块名等常见；仍给可读反馈
                lines.append(
                    str(
                        out.get("error")
                        or res.get("error")
                        or "启停需要明确模块/策略标识；请补充名称后再试。"
                    )
                )
        elif re.search(r"导出", text):
            out = invoke_allowed(
                self, catalog, "export_strategy_package", {}, short=short
            )
            res = out.get("result") or {}
            lines.append(
                str(
                    res.get("message")
                    or res.get("path")
                    or out.get("error")
                    or "导出请求已提交（请确认策略名）。"
                )
            )
        else:
            out = invoke_allowed(
                self, catalog, "list_strategy_summaries", {}, short=short
            )
            res = out.get("result") or {}
            items = res.get("summaries") or res.get("items") or []
            lines.append(f"本机策略摘要：{len(items)} 项。")
            for item in list(items)[:5]:
                name = (
                    item.get("key") or item.get("name")
                    if isinstance(item, dict)
                    else item
                )
                lines.append(f"- {name}")

        # 越界写工具应 deny（测用）
        if ctx.extras.get("probe_deny_write"):
            invoke_allowed(
                self, catalog, "write_file", {"path": "x"}, short=short
            )

        return StepResult(
            status="done",
            output="\n".join(lines) or self.stub_line,
            summary="work/general → tools",
            short_patch={
                "intent": "work",
                "status": "done",
                "path": _path(ctx, "general"),
                "work_entry": self.id,
                "visited": short.get("visited"),
            },
        )


def _entries() -> dict[str, ChainStep]:
    items: list[ChainStep] = [
        WorkScanChain(),
        WorkScanExecChain(),
        WorkStrategyAuthorChain(),
        WorkStrategyImproveChain(),
        WorkTagCreateChain(),
        WorkTagUpdateChain(),
        WorkDataRenewChain(),
        WorkDataLookupChain(),
        WorkDataContractChain(),
        WorkAnalyzeChain(),
        WorkPostAdapterChain(),
        WorkPostOrchestrateChain(),
        WorkGeneralChain(),
    ]
    return {str(c.id): c for c in items}


ENTRY_BY_ID: dict[str, ChainStep] = _entries()


def get_entry(chain_id: str) -> Optional[ChainStep]:
    return ENTRY_BY_ID.get(chain_id)

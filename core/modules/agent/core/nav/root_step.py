"""顶层 nav/root 的 Step 包装（ABC 侧）。

完整分流逻辑仍在 ``router.route``；此处把「必要特点」接到 NavStep，
便于 loop 统一调度。产品路径未切 loop 前可只作类型锚点。
"""

from __future__ import annotations

from typing import ClassVar

from core.modules.agent.core.infra.loop.step import NavStep
from core.modules.agent.core.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)


class RootNavStep(NavStep):
    id: ClassVar[str] = "nav/root"
    kind: ClassVar[StepKind] = "nav"

    def decide_policy(self) -> DecidePolicy:
        return "llm"

    def run(self, ctx: StepContext) -> StepResult:
        from core.modules.agent.core.nav.router import route

        decision = route(
            ctx.user_text,
            provider_id=ctx.provider_id,
            billing=ctx.billing,
            session_id=ctx.session_id,
        )
        if "user_parked" in (decision.flags or ()):
            from core.modules.agent.core.infra.llm.prompt_loader import load_reply

            reply = load_reply("parked").strip()
            return StepResult(
                status="done",
                output=reply,
                summary="nav/root → parked",
                short_patch={
                    "root_queue": [],
                    "root_kind": "chat",
                    "continues": False,
                    "tone": decision.tone,
                    "flags": list(decision.flags or ()),
                    "intent": "chat",
                    "route_source": "contract",
                },
            )
        queue = list(decision.queue or (decision.kind,))
        first = str(queue[0]) if queue else "explain"
        keeps_task = bool(decision.plan and decision.plan[0].continues)
        route_meta = {}
        if isinstance(ctx.billing, dict) and isinstance(ctx.billing.get("_route"), dict):
            route_meta = dict(ctx.billing["_route"])
        # 顶层选 intent：continue 到 intents/<first>（挂载约定）
        return StepResult(
            status="continue",
            next=f"intent/{first}",
            short_patch={
                "root_queue": queue,
                "root_kind": decision.kind,
                "continues": keeps_task,
                "tone": decision.tone,
                "flags": list(decision.flags or ()),
                "route_source": str(route_meta.get("source") or ""),
                "route": route_meta,
            },
            summary=f"nav/root → {first} ({route_meta.get('source') or '?'})",
        )

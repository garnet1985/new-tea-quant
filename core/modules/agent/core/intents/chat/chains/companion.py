"""chat/companion — 陪聊；有 provider 时带 narrow 记忆问模型。"""

from __future__ import annotations

import logging
from typing import Any, ClassVar, Dict, Mapping, Optional

from core.modules.agent.core.infra.loop.step import ChainStep
from core.modules.agent.core.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)

logger = logging.getLogger(__name__)

_FALLBACK = (
    "哈哈好呀，我在呢。"
    "有想聊的尽管说；要是想搞策略回测或看报告，随时喊新茶。"
)


class ChatCompanionChain(ChainStep):
    id: ClassVar[str] = "chat/companion"
    kind: ClassVar[StepKind] = "chain"

    def decide_policy(self) -> DecidePolicy:
        return "llm"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": ["web_search", "read_url"]}

    def run(self, ctx: StepContext) -> StepResult:
        draft = str(ctx.extras.get("chat_draft") or "").strip()
        if not draft:
            draft = _reply_with_memory(ctx) or _FALLBACK
        turns = int(ctx.short.get("chat_turns") or 0) + 1
        return StepResult(
            status="done",
            output=draft,
            summary="chat/companion",
            short_patch={
                "intent": "chat",
                "status": "done",
                "path": ["companion"],
                "chat_turns": turns,
                "last_intent": "chat",
            },
        )


def _reply_with_memory(ctx: StepContext) -> str:
    """narrow 记忆 + 单次 ask；失败 / 无 provider → 空串走兜底。"""
    pid = str(ctx.provider_id or "").strip()
    if not pid:
        return ""
    text = str(ctx.user_text or "").strip()
    if not text:
        return ""
    try:
        from core.modules.agent.core.infra.context.turn_messages import (
            memory_messages,
        )
        from core.modules.agent.core.infra.llm.complete import ask
        from core.modules.agent.core.infra.llm.prompt_loader import (
            load_prompt,
            load_section,
        )
        from core.modules.agent.core.policy.conf import (
            ASK_DEFAULT_MAX_TOKENS,
            PRODUCT_PROVIDER_ID,
        )

        identity = ""
        try:
            identity = load_section("brand/whoiam.md", "intro").strip()
        except Exception:
            identity = ""
        system = load_prompt(
            "intents/chat/prompts/system.md",
            variables={
                "tools": "本轮不调工具，直接自然语言回答。",
                "identity": identity,
            },
        ).rstrip()
        mem, _meta = memory_messages(ctx.session_id, lane="narrow")
        messages: list[Dict[str, str]] = [
            {"role": "system", "content": system},
            *mem,
            {"role": "user", "content": text},
        ]
        billing: Optional[Dict[str, Any]] = (
            ctx.billing if isinstance(ctx.billing, dict) else None
        )
        reply = ask(
            messages,
            provider_id=pid,
            max_tokens=ASK_DEFAULT_MAX_TOKENS,
            ntq_phase="act" if pid == PRODUCT_PROVIDER_ID else "local",
            ntq_intent="chat",
            billing=billing,
        )
        out = str(reply or "").strip()
        # 模型偶发吐工具 JSON：本链暂不跑工具环，弃用走兜底
        if out.startswith("{") and '"tool"' in out[:80]:
            return ""
        return out
    except Exception as exc:
        logger.warning("chat companion llm failed: %s", exc)
        return ""

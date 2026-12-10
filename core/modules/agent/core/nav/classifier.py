"""Navigator 分类：模型只出粗 action 计划（语气 + 用户顺序）。"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from core.modules.agent.contracts import AgentError
from core.modules.agent.core.policy.conf import (
    CLASSIFIER_HEAVY_PROVIDER_IDS,
    CLASSIFIER_MAX_TOKENS_HEAVY,
    CLASSIFIER_MAX_TOKENS_LIGHT,
    CLASSIFIER_TEMPERATURE,
    PRODUCT_PROVIDER_ID,
)
from core.modules.agent.core.infra.llm.complete import (
    accumulate_billing,
    complete_result,
    note_ask,
)
from core.modules.agent.core.infra.llm.prompt_loader import load_prompt
from core.modules.agent.core.infra.llm.turn_context import get_turn_id
from core.modules.agent.core.nav.plan import TurnPlan, parse_turn_plan

logger = logging.getLogger(__name__)

# 终态路由种类（confirm 非 root，误标在 parse/coerce 改写）
ROUTE_KINDS = frozenset(
    {
        "identity",
        "redline",
        "advice",
        "explain",
        "search",
        "work",
        "resume",
        "feedback",
        "chat",
        "gap",
        "unknown",
    }
)

def classify_route(
    text: str,
    *,
    provider_id: str = PRODUCT_PROVIDER_ID,
    billing: Optional[Dict[str, Any]] = None,
    memory_block: str = "",
) -> Optional[TurnPlan]:
    """返回粗计划；失败返回 None（由调用方正则兜底）。

    Provider=ntq 时打 ``ntq.phase=navigate``（Website 只选分流模型，不替本地出意图）。
    ``memory_block``：对话态 + 任务投影 + 最近几轮原文（见 ``_nav_memory_block``）。
    """
    raw = str(text or "").strip()
    if not raw:
        return None
    pid = str(provider_id or PRODUCT_PROVIDER_ID).strip() or PRODUCT_PROVIDER_ID
    # deepseek-flash（含 Website navigate 车道）会先占 reasoning_tokens；
    # 额度过小会出现 content 为空。
    max_tokens = (
        CLASSIFIER_MAX_TOKENS_HEAVY
        if pid in CLASSIFIER_HEAVY_PROVIDER_IDS
        else CLASSIFIER_MAX_TOKENS_LIGHT
    )
    block = str(memory_block or "").strip()
    user_content = (
        f"{block}\n\n用户本轮（请结合「最近对话」理解指代/纠错）：\n{raw}"
        if block
        else raw
    )
    try:
        extra = None
        if pid == PRODUCT_PROVIDER_ID:
            ntq: Dict[str, Any] = {"phase": "navigate", "intent": None}
            turn_id = ""
            if isinstance(billing, dict):
                turn_id = str(billing.get("turn_id") or "").strip()
            if not turn_id:
                turn_id = get_turn_id()
            if turn_id:
                ntq["turn_id"] = turn_id
            extra = {"ntq": ntq}
        nav_messages = [
            {
                "role": "system",
                "content": load_prompt(
                    "nav/prompts/classifier.md"
                ).rstrip(),
            },
            {"role": "user", "content": user_content},
        ]
        result = complete_result(
            nav_messages,
            provider_id=pid,
            max_tokens=max_tokens,
            temperature=CLASSIFIER_TEMPERATURE,
            extra_body=extra,
        )
        accumulate_billing(
            billing, result.ntq if isinstance(result.ntq, dict) else None
        )
        note_ask(
            billing,
            phase="navigate",
            intent="navigate",
            messages=nav_messages,
            reply=result.reply,
            usage=result.usage if isinstance(result.usage, dict) else None,
            ntq=result.ntq if isinstance(result.ntq, dict) else None,
            model=str(result.model or ""),
            provider_id=str(result.provider_id or pid or ""),
        )
        plan = parse_turn_plan(result.reply)
        if plan is not None:
            return plan
        logger.warning("router classifier bad reply: %s", (result.reply or "")[:160])
    except (AgentError, OSError, TimeoutError, ValueError) as exc:
        logger.warning("router classifier failed: %s", exc)
    except Exception as exc:
        logger.warning("router classifier unexpected: %s", exc)
    return None

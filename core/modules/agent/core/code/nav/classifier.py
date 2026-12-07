"""Navigator 分类：模型只出粗 action 计划（语气 + 用户顺序）。"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Sequence

from core.modules.agent.contracts import AgentError
from core.modules.agent.core.code.conf.conf import (
    CLASSIFIER_HEAVY_PROVIDER_IDS,
    CLASSIFIER_MAX_TOKENS_HEAVY,
    CLASSIFIER_MAX_TOKENS_LIGHT,
    CLASSIFIER_TEMPERATURE,
    PRODUCT_PROVIDER_ID,
)
from core.modules.agent.core.code.executor.shared.complete import (
    accumulate_billing,
    complete_result,
    note_ask,
)
from core.modules.agent.core.code.executor.shared.prompt_loader import load_prompt
from core.modules.agent.core.code.executor.shared.turn_context import get_turn_id
from core.modules.agent.core.code.nav.plan import TurnPlan, parse_turn_plan

logger = logging.getLogger(__name__)

ROUTE_KINDS = frozenset(
    {
        "identity",
        "redline",
        "advice",
        "explain",
        "work",
        "feedback",
        "confirm",
        "gap",
        "out_of_scope",
    }
)

# 正则兜底仍用的序。模型计划不走这里，按用户出现顺序。
_PIPELINE_RANK = {
    "redline": 0,
    "out_of_scope": 1,
    "gap": 2,
    "explain": 3,
    "advice": 4,
    "identity": 5,
    "feedback": 6,
    "confirm": 7,
    "work": 8,
}


def classify_route(
    text: str,
    *,
    provider_id: str = PRODUCT_PROVIDER_ID,
    billing: Optional[Dict[str, Any]] = None,
    memory_block: str = "",
) -> Optional[TurnPlan]:
    """返回粗计划；失败返回 None（由调用方正则兜底）。

    Provider=ntq 时打 ``ntq.phase=navigate``（Website 只选分流模型，不替本地出意图）。
    ``memory_block`` 为对话态投影（可选），非 transcript。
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
    user_content = f"{block}\n\n用户本轮：\n{raw}" if block else raw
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
        result = complete_result(
            [
                {
                    "role": "system",
                    "content": load_prompt(
                        "specific/nav/classifier.md"
                    ).rstrip(),
                },
                {"role": "user", "content": user_content},
            ],
            provider_id=pid,
            max_tokens=max_tokens,
            temperature=CLASSIFIER_TEMPERATURE,
            extra_body=extra,
        )
        accumulate_billing(
            billing, result.ntq if isinstance(result.ntq, dict) else None
        )
        note_ask(billing, phase="navigate", intent="")
        plan = parse_turn_plan(result.reply)
        if plan is not None:
            return plan
        logger.warning("router classifier bad reply: %s", (result.reply or "")[:160])
    except (AgentError, OSError, TimeoutError, ValueError) as exc:
        logger.warning("router classifier failed: %s", exc)
    except Exception as exc:
        logger.warning("router classifier unexpected: %s", exc)
    return None


def sort_pipeline(kinds: Sequence[str]) -> List[str]:
    uniq: List[str] = []
    for kind in kinds:
        key = str(kind or "").strip()
        if key in ROUTE_KINDS and key not in uniq:
            uniq.append(key)
    uniq.sort(key=lambda k: _PIPELINE_RANK.get(k, 99))
    return uniq

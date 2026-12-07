"""Navigator 分类：输出有序意图清单（先执行头一个，其余可引导确认）。"""

from __future__ import annotations

import json
import logging
import re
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
)
from core.modules.agent.core.code.executor.shared.prompt_loader import load_prompt
from core.modules.agent.core.code.executor.shared.turn_context import get_turn_id

logger = logging.getLogger(__name__)

ROUTE_KINDS = frozenset(
    {"identity", "advice", "out_of_scope", "guide_arch", "guide", "worker"}
)

# 清单排序：先处理红线/拒答/讲解，worker 常挂在末尾等用户确认
_PIPELINE_RANK = {
    "advice": 0,
    "out_of_scope": 1,
    "guide_arch": 2,
    "identity": 3,
    "guide": 4,
    "worker": 5,
}


def classify_route(
    text: str,
    *,
    provider_id: str = PRODUCT_PROVIDER_ID,
    billing: Optional[Dict[str, Any]] = None,
    memory_block: str = "",
) -> Optional[List[str]]:
    """返回有序 kinds；失败返回 None（由调用方正则兜底）。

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
                        "specific/navigator/classifier.md"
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
        kinds = parse_kinds(result.reply)
        if kinds:
            return kinds
        logger.warning("router classifier bad reply: %s", (result.reply or "")[:160])
    except (AgentError, OSError, TimeoutError, ValueError) as exc:
        logger.warning("router classifier failed: %s", exc)
    except Exception as exc:
        logger.warning("router classifier unexpected: %s", exc)
    return None


def parse_kinds(reply: str) -> Optional[List[str]]:
    body = str(reply or "").strip()
    if body.startswith("```"):
        body = re.sub(r"^```(?:json)?\s*", "", body)
        body = re.sub(r"\s*```$", "", body).strip()
    match = re.search(r"\{[^{}]*\}", body, flags=re.DOTALL)
    if match:
        try:
            payload = json.loads(match.group(0))
        except json.JSONDecodeError:
            payload = None
        if isinstance(payload, dict):
            normalized = _normalize_kinds(payload.get("kinds"))
            if normalized:
                return normalized
    return None


def sort_pipeline(kinds: Sequence[str]) -> List[str]:
    uniq: List[str] = []
    for kind in kinds:
        key = str(kind or "").strip()
        if key in ROUTE_KINDS and key not in uniq:
            uniq.append(key)
    uniq.sort(key=lambda k: _PIPELINE_RANK.get(k, 99))
    return uniq


def _normalize_kinds(raw_list: object) -> List[str]:
    if not isinstance(raw_list, list):
        return []
    cleaned: List[str] = []
    for item in raw_list:
        key = str(item or "").strip()
        if key in ROUTE_KINDS and key not in cleaned:
            cleaned.append(key)
    return sort_pipeline(cleaned) if cleaned else []

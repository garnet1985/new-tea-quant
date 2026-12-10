"""wiki 检索结果的 LLM 重排（默认开，命中数超阈值才触发，失败回退原序）。

为什么默认开也安全：
- 仅当 ``len(hits) > WIKI_RERANK_MIN_HITS`` 才调用模型，小结果集零开销；
- 候选截断到 ``WIKI_RERANK_CANDIDATES``，输出只要编号序列（短）；
- 任意异常（无 provider / 超时 / 解析失败）都原样返回，不影响检索可用性。
"""

from __future__ import annotations

import re
from typing import Any, Dict, List

from core.modules.agent_legacy.core.code.conf.conf import (
    WIKI_RERANK_CANDIDATES,
    WIKI_RERANK_ENABLED,
    WIKI_RERANK_MAX_TOKENS,
    WIKI_RERANK_MIN_HITS,
)
from core.modules.agent_legacy.core.code.executor.shared.turn_context import (
    get_provider_id,
)

_PROMPT = """你是检索重排器。给定用户问题与候选文档块，按相关性从高到低输出候选编号，只输出编号（逗号分隔），不相关的不要输出，不要解释。

问题：{query}
候选：
{candidates}

输出："""


def rerank_wiki_hits(query: str, hits: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if not WIKI_RERANK_ENABLED:
        return hits
    if len(hits) <= WIKI_RERANK_MIN_HITS:
        return hits
    provider_id = get_provider_id()
    if not provider_id:
        return hits  # 不在 agent turn 内（如独立评测），不重排

    candidates = hits[:WIKI_RERANK_CANDIDATES]
    lines: List[str] = []
    for i, h in enumerate(candidates):
        heading = str(h.get("heading") or "")
        path = str(h.get("path") or "")
        text = str(h.get("text") or "").replace("\n", " ")[:140]
        lines.append(f"[{i}] {path} | {heading} | {text}")
    prompt = _PROMPT.format(query=query, candidates="\n".join(lines))

    try:
        from core.modules.agent_legacy.core.code.executor.shared.complete import (
            complete_result,
        )

        result = complete_result(
            [{"role": "user", "content": prompt}],
            provider_id=provider_id,
            max_tokens=WIKI_RERANK_MAX_TOKENS,
            temperature=0.0,
        )
        reply = str(getattr(result, "reply", "") or "")
    except Exception:
        return hits

    order = _parse_order(reply, len(candidates))
    if not order:
        return hits
    mentioned = set(order)
    reranked = [candidates[i] for i in order]
    for i, h in enumerate(candidates):
        if i not in mentioned:
            reranked.append(h)
    reranked.extend(hits[WIKI_RERANK_CANDIDATES:])
    return reranked


def _parse_order(text: str, n: int) -> List[int]:
    seen: List[int] = []
    for tok in re.findall(r"\d+", text):
        i = int(tok)
        if 0 <= i < n and i not in seen:
            seen.append(i)
    return seen


__all__ = ["rerank_wiki_hits"]

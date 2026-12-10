"""search_wiki：经 NtqKnowledge 检索；可选 LLM 重排（agent 侧）。"""

from __future__ import annotations

from typing import Any, Dict, List

from core.modules.agent.core.code.policy.conf import SEARCH_FILES_MAX_HITS
from core.modules.ntq_knowledge import NtqKnowledge


def search_wiki(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """搜索产品 wiki（know_how / wiki 等 Markdown）。"""
    args = arguments if isinstance(arguments, dict) else {}
    extra = set(args) - {"query"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}
    query = args.get("query")
    out = NtqKnowledge.search_wiki(
        query if isinstance(query, str) else "",
        limit=SEARCH_FILES_MAX_HITS,
    )
    if not out.get("ok"):
        return out
    hits = list(out.get("hits") or [])
    hits = _apply_rerank(str(out.get("query") or ""), hits)
    truncated = len(hits) > SEARCH_FILES_MAX_HITS
    hits = hits[:SEARCH_FILES_MAX_HITS]
    out["hits"] = hits
    out["count"] = len(hits)
    out["truncated"] = truncated
    out["note"] = "产品说明书检索。外网新闻请用 web_search。"
    return out


def _apply_rerank(query: str, hits: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    try:
        from core.modules.agent.core.code.tools.general.rerank import (
            rerank_wiki_hits,
        )

        return rerank_wiki_hits(query, hits)
    except Exception:
        return hits

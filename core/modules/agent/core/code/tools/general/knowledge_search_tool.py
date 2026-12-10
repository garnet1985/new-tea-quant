"""search_knowledge：合并 wiki / framework_index（传参 scope）。"""

from __future__ import annotations

from typing import Any, Dict, List

from core.modules.agent.core.code.policy.conf import SEARCH_FILES_MAX_HITS
from core.modules.agent.core.code.tools.general.framework_index_tool import (
    _try_remote,
)
from core.modules.ntq_knowledge import NtqKnowledge
from core.modules.ntq_knowledge.const import SCOPE_ALL, SCOPE_INDEX, SCOPE_WIKI


def search_knowledge(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """统一知识检索。``scope``: wiki | index | all（默认 wiki）。"""
    args = arguments if isinstance(arguments, dict) else {}
    extra = set(args) - {"query", "scope", "limit"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}

    query = args.get("query")
    scope = str(args.get("scope") or SCOPE_WIKI).strip().lower() or SCOPE_WIKI
    limit = args.get("limit")

    remote_entries = None
    if scope in (SCOPE_INDEX, SCOPE_ALL):
        remote = _try_remote()
        if remote and remote.get("ok"):
            remote_entries = remote.get("entries")

    lim = SEARCH_FILES_MAX_HITS if limit is None else limit
    try:
        lim_i = int(lim)
    except (TypeError, ValueError):
        return {"ok": False, "error": "limit 须为整数"}

    out = NtqKnowledge.search(
        query if isinstance(query, str) else "",
        scope=scope,
        limit=lim_i,
        remote_index_entries=remote_entries,
    )

    # wiki 路径可选重排
    if out.get("ok") and scope == SCOPE_WIKI:
        hits = list(out.get("hits") or [])
        hits = _rerank(str(out.get("query") or ""), hits)
        out["hits"] = hits[:SEARCH_FILES_MAX_HITS]
        out["count"] = len(out["hits"])
    elif out.get("ok") and scope == SCOPE_ALL and isinstance(out.get("wiki"), dict):
        wiki = dict(out["wiki"])
        hits = list(wiki.get("hits") or [])
        hits = _rerank(str(out.get("query") or ""), hits)
        wiki["hits"] = hits[:SEARCH_FILES_MAX_HITS]
        wiki["count"] = len(wiki["hits"])
        out["wiki"] = wiki
        out["hits"] = wiki["hits"]
        out["count"] = int(wiki.get("count") or 0) + int(
            (out.get("index") or {}).get("count") or 0
        )

    if out.get("ok"):
        out["note"] = (
            f"search_knowledge scope={scope}。"
            "外网请用 web_search；模块契约用 search_files/read_file root=module_doc。"
        )
    return out


def _rerank(query: str, hits: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    try:
        from core.modules.agent.core.code.tools.general.rerank import (
            rerank_wiki_hits,
        )

        return rerank_wiki_hits(query, hits)
    except Exception:
        return hits

"""NtqKnowledge 门面 — 产品 wiki / framework_index 本地检索。"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from core.modules.ntq_knowledge.const import (
    SCOPE_ALL,
    SCOPE_INDEX,
    SCOPE_WIKI,
    SCOPES,
)
from core.modules.ntq_knowledge.constants.limits import (
    INDEX_DEFAULT_LIMIT,
    SEARCH_QUERY_MAX_CHARS,
)
from core.modules.ntq_knowledge.core.framework_index import (
    load_local_entries,
    match_entries,
    normalize_remote_entries,
)
from core.modules.ntq_knowledge.core.paths import (
    framework_index_path,
    module_root,
    wiki_root,
)
from core.modules.ntq_knowledge.core.wiki_search import search_wiki_corpus


class NtqKnowledge:
    """知识库门面：语料与检索同模块。

    远端 framework_index / LLM 重排由调用方（如 agent）可选叠加，本模块只做本地。
    """

    @classmethod
    def module_root(cls) -> Path:
        return module_root()

    @classmethod
    def wiki_root(cls) -> Path:
        return wiki_root()

    @classmethod
    def framework_index_path(cls) -> Path:
        return framework_index_path()

    @classmethod
    def search_wiki(
        cls,
        query: str,
        *,
        limit: Optional[int] = None,
    ) -> Dict[str, Any]:
        err = cls._check_query(query)
        if err:
            return err
        return search_wiki_corpus(str(query).strip(), limit=limit)

    @classmethod
    def wiki_catalog(cls) -> List[Dict[str, Any]]:
        """目录条目（id/title/summary），供 LLM 选卡；frontmatter 为 SSOT。"""
        from core.modules.ntq_knowledge.core.wiki_search import (
            wiki_catalog_entries,
        )

        return wiki_catalog_entries()

    @classmethod
    def read_page(cls, rel_path: str, *, max_chars: Optional[int] = None) -> Dict[str, Any]:
        """读 wiki 页正文（选卡后喂正文）。"""
        from core.modules.ntq_knowledge.core.wiki_search import read_wiki_page

        if max_chars is None:
            return read_wiki_page(rel_path)
        return read_wiki_page(rel_path, max_chars=max_chars)

    @classmethod
    def lookup_index(
        cls,
        query: str,
        *,
        limit: Optional[int] = None,
        remote_entries: Any = None,
    ) -> Dict[str, Any]:
        """本地 framework_index；若传入 ``remote_entries`` 则优先用远端规范化结果。"""
        err = cls._check_query(query)
        if err:
            return err
        q = str(query).strip()
        lim = INDEX_DEFAULT_LIMIT if limit is None else int(limit)

        source = "local"
        version = None
        entries = normalize_remote_entries(remote_entries) if remote_entries else []
        if entries:
            source = "remote"
        else:
            entries = load_local_entries()
            source = "local"

        if not entries:
            return {
                "ok": False,
                "error": "框架索引不可用（本地 framework_index.md 缺失）",
                "query": q,
                "source": source,
                "hits": [],
                "count": 0,
            }

        hits = match_entries(q, entries, limit=lim)
        return {
            "ok": True,
            "query": q,
            "source": source,
            "version": version,
            "hits": hits,
            "count": len(hits),
            "note": "框架「怎么算 / 在哪实现」导航（本地索引；远端由调用方注入）。",
        }

    @classmethod
    def search(
        cls,
        query: str,
        *,
        scope: str = SCOPE_WIKI,
        limit: Optional[int] = None,
        remote_index_entries: Any = None,
    ) -> Dict[str, Any]:
        """统一检索：``scope=wiki|index|all``。"""
        err = cls._check_query(query)
        if err:
            return err
        scope_key = str(scope or SCOPE_WIKI).strip().lower()
        if scope_key not in SCOPES:
            return {
                "ok": False,
                "error": f"scope 须为 {sorted(SCOPES)}",
                "query": str(query).strip(),
                "scope": scope_key,
                "hits": [],
                "count": 0,
            }
        q = str(query).strip()
        if scope_key == SCOPE_WIKI:
            out = cls.search_wiki(q, limit=limit)
            out["scope"] = SCOPE_WIKI
            return out
        if scope_key == SCOPE_INDEX:
            out = cls.lookup_index(
                q, limit=limit, remote_entries=remote_index_entries
            )
            out["scope"] = SCOPE_INDEX
            return out

        # all：wiki + index 分桶
        wiki = cls.search_wiki(q, limit=limit)
        index = cls.lookup_index(
            q, limit=limit, remote_entries=remote_index_entries
        )
        return {
            "ok": bool(wiki.get("ok") or index.get("ok")),
            "query": q,
            "scope": SCOPE_ALL,
            "wiki": wiki,
            "index": index,
            "hits": list(wiki.get("hits") or [])[: (limit or 20)],
            "count": int(wiki.get("count") or 0) + int(index.get("count") or 0),
            "note": "scope=all：hits 以 wiki 为主；完整见 wiki / index 字段。",
        }

    @classmethod
    def _check_query(cls, query: Any) -> Optional[Dict[str, Any]]:
        if not isinstance(query, str) or not query.strip():
            return {
                "ok": False,
                "error": "query 不能为空",
                "query": "",
                "hits": [],
                "count": 0,
            }
        if len(query.strip()) > SEARCH_QUERY_MAX_CHARS:
            return {
                "ok": False,
                "error": f"query 最多 {SEARCH_QUERY_MAX_CHARS} 个字符",
                "query": query.strip()[:SEARCH_QUERY_MAX_CHARS],
                "hits": [],
                "count": 0,
            }
        return None

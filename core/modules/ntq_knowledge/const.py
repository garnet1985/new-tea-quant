"""对外常量。"""

from __future__ import annotations

from core.modules.ntq_knowledge.constants.limits import (
    INDEX_DEFAULT_LIMIT,
    SEARCH_MAX_HITS,
    SEARCH_QUERY_MAX_CHARS,
    SEARCH_SNIPPET_MAX_CHARS,
)

# 检索 scope（search 门面）
SCOPE_WIKI = "wiki"
SCOPE_INDEX = "index"
SCOPE_ALL = "all"
SCOPES = frozenset({SCOPE_WIKI, SCOPE_INDEX, SCOPE_ALL})

__all__ = [
    "INDEX_DEFAULT_LIMIT",
    "SEARCH_MAX_HITS",
    "SEARCH_QUERY_MAX_CHARS",
    "SEARCH_SNIPPET_MAX_CHARS",
    "SCOPE_ALL",
    "SCOPE_INDEX",
    "SCOPE_WIKI",
    "SCOPES",
]

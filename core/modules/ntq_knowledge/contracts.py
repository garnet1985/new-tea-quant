"""跨模块类型（检索结果形状）。"""

from __future__ import annotations

from typing import Any, Dict, List, NotRequired, TypedDict


class WikiHit(TypedDict):
    path: str
    heading: str
    line: int
    text: str


class IndexHit(TypedDict):
    id: str
    title: str
    keywords: List[str]
    wiki: str
    module: str
    code: List[str]
    note: str


class SearchResult(TypedDict):
    ok: bool
    query: str
    scope: str
    hits: List[Dict[str, Any]]
    count: int
    truncated: NotRequired[bool]
    source: NotRequired[str]
    error: NotRequired[str]
    note: NotRequired[str]


__all__ = ["WikiHit", "IndexHit", "SearchResult"]

"""search_wiki：在 ntq_wiki 内按子串检索说明书。"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Tuple

from core.modules.agent_legacy.core.code.conf.conf import (
    SEARCH_FILES_MAX_HITS,
    SEARCH_FILES_MAX_LINE_CHARS,
)

_WIKI_ROOT = (
    Path(__file__).resolve().parents[3] / "content" / "ntq_wiki"
)


def search_wiki(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """搜索产品 wiki（know_how / wiki 等 Markdown）。"""
    args = arguments if isinstance(arguments, dict) else {}
    extra = set(args) - {"query"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}
    query = args.get("query")
    if not isinstance(query, str) or not query.strip():
        return {"ok": False, "error": "query 不能为空"}
    query = query.strip()
    if len(query) > 120:
        return {"ok": False, "error": "query 最多 120 个字符"}

    root = _WIKI_ROOT.resolve()
    if not root.is_dir():
        return {"ok": False, "error": "wiki 目录不可用"}

    hits = _collect_hits(root, query)
    truncated = len(hits) > SEARCH_FILES_MAX_HITS
    hits = hits[:SEARCH_FILES_MAX_HITS]
    return {
        "ok": True,
        "query": query,
        "hits": hits,
        "count": len(hits),
        "truncated": truncated,
        "note": "产品说明书检索。外网新闻请用 web_search。",
    }


def _collect_hits(root: Path, query: str) -> List[Dict[str, Any]]:
    tokens = [t for t in query.split() if t]
    scored: List[Tuple[int, Dict[str, Any]]] = []
    for path in sorted(root.rglob("*.md")):
        try:
            path.relative_to(root)
        except ValueError:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if text.startswith("---"):
            end = text.find("\n---", 3)
            if end != -1:
                text = text[end + 4 :].lstrip("\n")
        rel = path.relative_to(root).as_posix()
        for i, line in enumerate(text.splitlines(), start=1):
            score = _line_score(line, query, tokens)
            if score <= 0:
                continue
            snippet = line.strip()
            if len(snippet) > SEARCH_FILES_MAX_LINE_CHARS:
                snippet = snippet[:SEARCH_FILES_MAX_LINE_CHARS] + "…"
            scored.append(
                (score, {"path": rel, "line": i, "text": snippet})
            )
    scored.sort(key=lambda row: (-row[0], row[1]["path"], row[1]["line"]))
    return [hit for _score, hit in scored]


def _line_score(line: str, query: str, tokens: List[str]) -> int:
    """整句命中优先；否则按空白分词命中数（避免「fees 费率 settings」零结果）。"""
    low = line.lower()
    if query in line or query.lower() in low:
        return 100 + len(tokens)
    if len(tokens) <= 1:
        return 0
    score = 0
    for token in tokens:
        if token in line or token.lower() in low:
            score += 1
    return score

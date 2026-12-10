"""本地 wiki Markdown 按标题块检索。"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

from core.modules.ntq_knowledge.constants.limits import (
    SEARCH_MAX_HITS,
    SEARCH_SNIPPET_MAX_CHARS,
)
from core.modules.ntq_knowledge.core.aliases import expand_terms
from core.modules.ntq_knowledge.core.paths import wiki_root


def search_wiki_corpus(
    query: str,
    *,
    limit: int | None = None,
    snippet_max: int | None = None,
) -> Dict[str, Any]:
    """在模块内 wiki 语料检索；不含 LLM 重排（由调用方可选后处理）。"""
    q = str(query or "").strip()
    root = wiki_root().resolve()
    if not root.is_dir():
        return {"ok": False, "error": "wiki 目录不可用", "query": q, "hits": [], "count": 0}

    cap = max(1, int(limit if limit is not None else SEARCH_MAX_HITS))
    snip = max(40, int(snippet_max if snippet_max is not None else SEARCH_SNIPPET_MAX_CHARS))
    hits = _collect_hits(root, q, snippet_max=snip)
    truncated = len(hits) > cap
    hits = hits[:cap]
    return {
        "ok": True,
        "query": q,
        "hits": hits,
        "count": len(hits),
        "truncated": truncated,
        "note": "产品说明书检索（本地）。",
    }


def _collect_hits(root: Path, query: str, *, snippet_max: int) -> List[Dict[str, Any]]:
    scored: List[Tuple[int, Dict[str, Any]]] = []
    q_terms = expand_terms(query)
    for path in sorted(root.rglob("*.md")):
        try:
            path.relative_to(root)
        except ValueError:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        body = text
        if text.startswith("---"):
            end = text.find("\n---", 3)
            if end != -1:
                body = text[end + 4 :].lstrip("\n")
        rel = path.relative_to(root).as_posix()
        for heading, line_no, block in _split_blocks(body):
            score = _block_score(heading, block, query, q_terms)
            if score <= 0:
                continue
            snippet = block.strip()
            if len(snippet) > snippet_max:
                snippet = snippet[:snippet_max] + "…"
            scored.append(
                (
                    score,
                    {
                        "path": rel,
                        "heading": heading,
                        "line": line_no,
                        "text": snippet,
                    },
                )
            )
    scored.sort(key=lambda row: (-row[0], row[1]["path"], row[1]["line"]))
    return [hit for _score, hit in scored]


def _split_blocks(body: str) -> List[Tuple[str, int, str]]:
    lines = body.splitlines()
    blocks: List[Tuple[str, int, str]] = []
    cur_heading = ""
    cur_line = 1
    buf: List[str] = []
    for i, line in enumerate(lines, start=1):
        stripped = line.lstrip()
        if stripped.startswith("#"):
            if buf or cur_heading:
                blocks.append((cur_heading, cur_line, "\n".join(buf).strip()))
            cur_heading = stripped.lstrip("#").strip()
            cur_line = i
            buf = [line]
        else:
            buf.append(line)
    if buf or cur_heading:
        blocks.append((cur_heading, cur_line, "\n".join(buf).strip()))
    return blocks


def _block_score(heading: str, block: str, query: str, q_terms: Set[str]) -> int:
    low_block = block.lower()
    low_heading = heading.lower()
    if query in block or query.lower() in low_block:
        return 100 + len(q_terms)
    score = 0
    for term in q_terms:
        if not term:
            continue
        if term in low_heading:
            score += 8
        elif term in low_block:
            score += 1
    return score

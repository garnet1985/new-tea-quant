"""search_wiki：在 ntq_wiki 内按标题块检索说明书（别名扩展 + 标题加权）。"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Tuple

from core.modules.agent_legacy.core.code.conf.conf import (
    SEARCH_FILES_MAX_HITS,
    SEARCH_FILES_MAX_LINE_CHARS,
)
from core.modules.agent_legacy.core.code.tools.general.retrieval_aliases import (
    expand_terms,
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
    hits = _apply_rerank(query, hits)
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
    """按标题块（``#``/``##``…）检索：标题命中加权、块内多词累加。

    替代旧版逐行子串：换说法 / 多词不在同一行时不再零命中。
    """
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
            if len(snippet) > SEARCH_FILES_MAX_LINE_CHARS:
                snippet = snippet[:SEARCH_FILES_MAX_LINE_CHARS] + "…"
            scored.append(
                (
                    score,
                    {"path": rel, "heading": heading, "line": line_no, "text": snippet},
                )
            )
    scored.sort(key=lambda row: (-row[0], row[1]["path"], row[1]["line"]))
    return [hit for _score, hit in scored]


def _split_blocks(body: str) -> List[Tuple[str, int, str]]:
    """按 Markdown 标题切块：返回 ``(heading, line_no, block_text)``。"""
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


def _block_score(heading: str, block: str, query: str, q_terms: set) -> int:
    """标题命中高权重；块正文命中扩展词累加；整串命中封顶。"""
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


def _apply_rerank(query: str, hits: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """B3：LLM 重排（默认开）。任意异常回退原序，不影响检索可用性。"""
    try:
        from core.modules.agent_legacy.core.code.tools.general.rerank import (
            rerank_wiki_hits,
        )

        return rerank_wiki_hits(query, hits)
    except Exception:
        return hits

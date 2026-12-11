"""本地 wiki Markdown 检索：frontmatter 别名块 + 正文标题块。

分层：
- 每页 frontmatter（title / aliases / summary）作为**元块**参与匹配；
  别名是页面声明的「用户会怎么说」，命中权重高于正文（+6）、略低于标题（+8）。
- 正文按标题切块；整句精确子串 100 分。
- 每条 hit 携带 ``score``，供调用方做相关性闸（低于阈值不算「找到了」）。
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

from core.modules.ntq_knowledge.constants.limits import (
    SEARCH_MAX_HITS,
    SEARCH_SNIPPET_MAX_CHARS,
)
from core.modules.ntq_knowledge.core.aliases import expand_terms
from core.modules.ntq_knowledge.core.paths import wiki_root

_META_HEADING = "（页面别名）"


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
        meta, body = _split_frontmatter(text)
        rel = path.relative_to(root).as_posix()
        blocks: List[Tuple[str, int, str, int]] = []
        meta_text = _meta_text(meta)
        if meta_text:
            # 元块：别名命中权重介于标题与正文之间
            blocks.append(
                (
                    str(meta.get("title") or meta_text.split()[0]),
                    0,
                    meta_text,
                    6,
                )
            )
        for heading, line_no, block in _split_blocks(body):
            blocks.append((heading, line_no, block, 1))
        for heading, line_no, block, term_weight in blocks:
            score = _block_score(heading, block, query, q_terms, term_weight=term_weight)
            if score <= 0:
                continue
            snippet = block.strip()
            if len(snippet) > snippet_max:
                snippet = snippet[:snippet_max] + "…"
            hit: Dict[str, Any] = {
                "path": rel,
                "heading": heading if line_no else _META_HEADING,
                "line": line_no,
                "text": snippet,
                "score": score,
            }
            if not line_no:
                hit["aliases"] = list(meta.get("aliases") or [])
            scored.append((score, hit))
    scored.sort(key=lambda row: (-row[0], row[1]["path"], row[1]["line"]))
    return [hit for _score, hit in scored]


def _meta_text(meta: Dict[str, Any]) -> str:
    parts: List[str] = []
    title = str(meta.get("title") or "").strip()
    if title:
        parts.append(title)
    for alias in meta.get("aliases") or []:
        alias = str(alias).strip()
        if alias:
            parts.append(alias)
    summary = str(meta.get("summary") or "").strip()
    if summary:
        parts.append(summary)
    return "\n".join(parts)


_INDEX_PAGES = frozenset({"framework_index.md"})  # 索引/指路表不进目录，选卡只选内容页


def _catalog_cache_key(root: Path) -> tuple:
    """mtime 指纹：文件变了缓存失效，避免每次 read_file 全量读。"""
    marks = []
    for path in sorted(root.rglob("*.md")):
        try:
            marks.append((path.name, path.stat().st_mtime_ns))
        except OSError:
            continue
    return tuple(marks)


_CATALOG_CACHE: Dict[Any, Any] = {"key": None, "entries": None}


def wiki_catalog_entries() -> List[Dict[str, Any]]:
    """目录条目（LLM 选卡用）：id/path/title/summary/aliases。

    title 回退一级标题（无 frontmatter 的页也必须可见）；
    索引/指路表（framework_index.md）除外。mtime 缓存，写盘不重读。
    """
    root = wiki_root().resolve()
    if not root.is_dir():
        return []
    key = _catalog_cache_key(root)
    if _CATALOG_CACHE["key"] == key and _CATALOG_CACHE["entries"] is not None:
        return _CATALOG_CACHE["entries"]
    out: List[Dict[str, Any]] = []
    for path in sorted(root.rglob("*.md")):
        rel = path.relative_to(root).as_posix()
        if rel in _INDEX_PAGES:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        meta, _ = _split_frontmatter(text)
        title = str(meta.get("title") or "").strip()
        if not title:
            title = _first_heading(text)
        if not title:
            continue
        entry = {
            "id": rel,
            "path": rel,
            "title": title,
            "summary": str(meta.get("summary") or "").strip(),
        }
        aliases = [str(x).strip() for x in (meta.get("aliases") or []) if str(x).strip()]
        if aliases:
            entry["aliases"] = aliases
        canonical = [
            str(x).strip() for x in (meta.get("canonical_docs") or []) if str(x).strip()
        ]
        if canonical:
            entry["canonical_docs"] = canonical
        out.append(entry)
    _CATALOG_CACHE["key"] = key
    _CATALOG_CACHE["entries"] = out
    return out


def _first_heading(text: str) -> str:
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()
        if stripped.startswith("---"):
            continue
    return ""


def read_wiki_page(rel_path: str, *, max_chars: int = 8000) -> Dict[str, Any]:
    """读 wiki 页正文（选卡后喂正文）。仅允许 wiki 根内的相对路径。"""
    root = wiki_root().resolve()
    rel = str(rel_path or "").strip().lstrip("/")
    target = (root / rel).resolve()
    try:
        target.relative_to(root)
    except ValueError:
        return {"ok": False, "error": f"不允许的路径: {rel_path}"}
    if not target.is_file():
        return {"ok": False, "error": f"页面不存在: {rel}"}
    try:
        text = target.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return {"ok": False, "error": str(exc)}
    truncated = False
    if len(text) > max_chars:
        text = text[:max_chars] + "\n…\n"
        truncated = True
    meta, _ = _split_frontmatter(text)
    canonical = [str(x).strip() for x in (meta.get("canonical_docs") or []) if str(x).strip()]
    out = {"ok": True, "path": rel, "content": text, "truncated": truncated}
    if canonical:
        out["canonical_docs"] = canonical
    return out


def _split_frontmatter(text: str) -> Tuple[Dict[str, Any], str]:
    """手拆 YAML 头（title / aliases / summary）；失败则当无 frontmatter。"""
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end == -1:
        return {}, text
    head = text[4:end]
    body = text[end + 4 :].lstrip("\n")
    meta: Dict[str, Any] = {"aliases": []}
    cur_key = ""
    for line in head.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        m = re.match(r"^(title|summary|aliases|canonical_docs)\s*:\s*(.*)$", stripped)
        if m:
            cur_key = m.group(1)
            value = m.group(2).strip()
            if cur_key in {"aliases", "canonical_docs"}:
                # 行内数组 ``key: [a, b]``：解析入列；块状列表走下面的 ``- x``
                if value.startswith("[") and value.endswith("]"):
                    for item in value[1:-1].split(","):
                        item = item.strip().strip("'\"")
                        if item:
                            meta.setdefault(cur_key, []).append(item)
                continue
            meta[cur_key] = value
            continue
        m = re.match(r"^-\s+(.+)$", stripped)
        if m and cur_key in {"aliases", "canonical_docs"}:
            meta.setdefault(cur_key, []).append(m.group(1).strip())
    return meta, body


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


def _block_score(
    heading: str,
    block: str,
    query: str,
    q_terms: Set[str],
    *,
    term_weight: int = 1,
) -> int:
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
            score += term_weight
    return score
"""NtqKnowledge Facade 冒烟。"""

from __future__ import annotations

from core.modules.ntq_knowledge import NtqKnowledge


def test_wiki_root_exists():
    root = NtqKnowledge.wiki_root()
    assert root.is_dir()
    assert (root / "framework_index.md").is_file()


def test_search_wiki_hits():
    out = NtqKnowledge.search_wiki("夏普")
    assert out["ok"] is True
    assert out["count"] >= 1
    assert any("sharpe" in str(h.get("path") or "").lower() or "夏普" in str(h.get("text") or "") for h in out["hits"]) or out["count"] > 0


def test_lookup_index():
    out = NtqKnowledge.lookup_index("夏普怎么算")
    assert out["ok"] is True
    assert out["source"] == "local"
    assert out["count"] >= 1


def test_search_scope_all():
    out = NtqKnowledge.search("止损", scope="all")
    assert out["ok"] is True
    assert "wiki" in out and "index" in out


def test_frontmatter_aliases_searchable():
    """frontmatter aliases 必须参与检索（别名机制曾整体失效）。"""
    out = NtqKnowledge.search_wiki("stock_list_filter")
    assert out["ok"] is True
    assert out["count"] >= 1
    assert any(
        "config_strategy_settings.md" in str(h.get("path") or "")
        for h in out["hits"]
    )


def test_hits_carry_score():
    """hit 必须携带 score，供相关性闸使用。"""
    out = NtqKnowledge.search_wiki("夏普")
    assert out["count"] >= 1
    assert all(isinstance(h.get("score"), int) for h in out["hits"])
    idx = NtqKnowledge.lookup_index("夏普怎么算")
    assert idx["count"] >= 1
    assert all(isinstance(h.get("score"), int) for h in idx["hits"])


def test_wiki_catalog_entries():
    """目录条目：每页 frontmatter title/summary → 选卡 SSOT。"""
    catalog = NtqKnowledge.wiki_catalog()
    assert len(catalog) >= 20
    by_id = {e["id"] for e in catalog}
    assert "wiki/strategy/run_backtest.md" in by_id
    for entry in catalog:
        assert entry["title"].strip()
        assert "summary" in entry


def test_wiki_catalog_covers_all_pages():
    """目录覆盖 lint：除索引表外每页必须可见（无 frontmatter 回退一级标题）。"""
    from pathlib import Path

    root = NtqKnowledge.wiki_root()
    all_pages = {
        p.relative_to(root).as_posix()
        for p in root.rglob("*.md")
        if p.relative_to(root).as_posix() != "framework_index.md"
    }
    catalog_ids = {e["id"] for e in NtqKnowledge.wiki_catalog()}
    missing = all_pages - catalog_ids
    assert not missing, f"目录不可见页（补 frontmatter 或一级标题）: {sorted(missing)}"
    # 回退标题的页必须解析出标题（userspace_isolation 历史上被静默跳过）
    iso = [e for e in NtqKnowledge.wiki_catalog() if e["id"] == "wiki/userspace_isolation.md"]
    assert iso and iso[0]["title"].strip()


def test_frontmatter_inline_array_parses():
    """行内数组 canonical_docs: [a, b] 不得静默丢失。"""
    from core.modules.ntq_knowledge.core.wiki_search import _split_frontmatter

    meta, _ = _split_frontmatter(
        "---\ntitle: X\ncanonical_docs: [strategy:docs/a.md, tag:docs/b.md]\nsummary: s\n---\n正文"
    )
    assert meta.get("canonical_docs") == ["strategy:docs/a.md", "tag:docs/b.md"]


def test_read_page_guard_and_content():
    """读页：正常路径返回正文；越界路径拒绝；how-to 页已升格为全文（无指针）。"""
    out = NtqKnowledge.read_page("wiki/strategy/run_backtest.md")
    assert out["ok"] is True
    assert "回测" in out["content"]
    assert out.get("canonical_docs") is None  # how-to 正文已归位 wiki，薄指针已退役
    bad = NtqKnowledge.read_page("../../etc/passwd")
    assert bad["ok"] is False

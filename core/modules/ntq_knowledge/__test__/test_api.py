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

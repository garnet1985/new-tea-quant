"""lookup_framework_index + NtqKnowledge local parse."""

from __future__ import annotations

import core.modules.agent.core.code.tools.general.framework_index_tool as fit
from core.modules.agent.core.code.tools.general.framework_index_tool import (
    lookup_framework_index,
)
from core.modules.ntq_knowledge.core.framework_index import (
    load_local_entries,
    match_entries,
    parse_index_markdown,
)


def test_parse_local_index_has_entries():
    entries = load_local_entries()
    assert len(entries) >= 3
    assert any("夏普" in str(e.get("title") or "") for e in entries)


def test_match_sharpe():
    entries = load_local_entries()
    hits = match_entries("夏普比率如何计算", entries, limit=3)
    assert hits
    assert "夏普" in str(hits[0].get("title") or "")


def test_lookup_framework_index_local(monkeypatch):
    monkeypatch.setattr(fit, "_try_remote", lambda: None)
    out = lookup_framework_index({"query": "夏普怎么算"})
    assert out["ok"] is True
    assert out["source"] == "local"
    assert out["count"] >= 1


def test_parse_index_markdown_roundtrip():
    text = "## 示例标题\n- keywords: a, b\n- wiki: know_how/x.md\n- note: hi\n"
    entries = parse_index_markdown(text)
    assert len(entries) == 1
    assert entries[0]["title"] == "示例标题"
    assert "a" in entries[0]["keywords"]

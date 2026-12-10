"""search_knowledge 合并入口。"""

from __future__ import annotations

from core.modules.agent.core.code.tools.general.knowledge_search_tool import (
    search_knowledge,
)


def test_scope_wiki():
    out = search_knowledge({"query": "夏普", "scope": "wiki"})
    assert out["ok"] is True
    assert out["count"] >= 1


def test_scope_index():
    out = search_knowledge({"query": "夏普怎么算", "scope": "index"})
    assert out["ok"] is True
    assert out.get("source") in {"local", "remote"}


def test_scope_all():
    out = search_knowledge({"query": "止损", "scope": "all"})
    assert out["ok"] is True
    assert "wiki" in out and "index" in out

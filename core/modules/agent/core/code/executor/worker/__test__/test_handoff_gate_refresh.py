"""handoff 后同轮刷新白名单。"""

from __future__ import annotations

from core.modules.agent.core.code.executor.worker.pipeline import _refresh_work_gate
from core.modules.agent.core.code.tools.tool_catalog import ToolCatalog


def test_refresh_work_gate_switches_allowlist() -> None:
    catalog = ToolCatalog()
    messages = [
        {"role": "system", "content": "old"},
        {"role": "user", "content": "hi"},
    ]
    allow, names, lane, kind, ideate = _refresh_work_gate(
        catalog,
        messages,
        work_lane="tag",
        work_kind="author",
    )
    assert lane == "tag"
    assert kind == "author"
    assert ideate is False
    assert allow is not None
    assert "tag_ops" in allow
    assert "strategy_ops" not in allow
    assert "tag_ops" in names
    assert messages[0]["role"] == "system"
    assert "tag_ops" in messages[0]["content"]
    assert any(
        m.get("role") == "user" and "白名单已切换" in str(m.get("content") or "")
        for m in messages
    )

"""invoke_allowed：闸门 deny + 放行 run_tool。"""

from __future__ import annotations

from typing import Any, ClassVar, Dict, Mapping
from unittest.mock import MagicMock

from core.modules.agent.core.infra.loop.invoke import invoke_allowed
from core.modules.agent.core.infra.loop.step import ChainStep
from core.modules.agent.core.infra.loop.types import (
    DecidePolicy,
    StepContext,
    StepKind,
    StepResult,
)


class _ProbeChain(ChainStep):
    id: ClassVar[str] = "test/probe"
    kind: ClassVar[StepKind] = "chain"

    def decide_policy(self) -> DecidePolicy:
        return "fixed"

    def tool_policy(self) -> Mapping[str, object]:
        return {"include": ["search_knowledge", "web_search"]}

    def run(self, ctx: StepContext) -> StepResult:
        return StepResult(status="done")


def test_invoke_denied_records_visited(monkeypatch):
    step = _ProbeChain()
    catalog = MagicMock()
    catalog.list_tools.return_value = [
        MagicMock(name="search_knowledge"),
        MagicMock(name="web_search"),
        MagicMock(name="write_file"),
    ]
    # list_tools returns specs with .name
    for spec, n in zip(
        catalog.list_tools.return_value,
        ["search_knowledge", "web_search", "write_file"],
        strict=True,
    ):
        spec.name = n

    short: Dict[str, Any] = {}
    out = invoke_allowed(step, catalog, "write_file", {}, short=short)
    assert out["denied"] is True
    assert out["ok"] is False
    assert short["visited"][0]["denied"] is True
    assert short["visited"][0]["tool"] == "write_file"


def test_invoke_allowed_calls_run_tool(monkeypatch):
    import importlib

    step = _ProbeChain()
    catalog = MagicMock()
    catalog.list_tools.return_value = [MagicMock(name="x")]
    catalog.list_tools.return_value[0].name = "search_knowledge"

    called: Dict[str, Any] = {}

    def fake_run(cat, name, arguments):
        called["name"] = name
        called["arguments"] = arguments
        return {"ok": True, "hits": [{"path": "a.md"}]}

    invoke_mod = importlib.import_module("core.modules.agent.core.infra.loop.invoke")
    monkeypatch.setattr(invoke_mod, "run_tool", fake_run)
    short: Dict[str, Any] = {}
    out = invoke_allowed(
        step, catalog, "search_knowledge", {"query": "夏普"}, short=short
    )
    assert out["ok"] is True
    assert out["denied"] is False
    assert called["name"] == "search_knowledge"
    assert short["visited"][0]["ok"] is True

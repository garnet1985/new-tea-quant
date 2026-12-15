"""Step chain trace：内存帧 + debug 落盘。"""

from __future__ import annotations

from pathlib import Path

import pytest

from core.modules.agent.constants import DEBUG_ENV, LAB_ENV
from core.modules.agent.core.infra.lab import chain_log as clog
from core.modules.agent.core.infra.loop.trace import (
    begin_trace,
    get_trace,
    note_llm_on_current_frame,
    record_step,
    reset_trace,
    snapshot_trace,
)
from core.modules.agent.core.infra.loop.types import StepResult
from core.modules.agent.core.intents.explain.run import run as explain_run
from core.modules.agent.core.intents.work.run import run as work_run


@pytest.fixture(autouse=True)
def _clear_trace():
    reset_trace()
    yield
    reset_trace()


def test_record_frames_and_llm_attach():
    begin_trace("夏普怎么算", session_id="s1", intent="explain")
    record_step(
        "nav/explain",
        kind="nav",
        result=StepResult(status="continue", next="explain/gather_concept"),
        ms=1.5,
        visit_key="nav:nav/explain→explain/gather_concept",
        fp="abc",
        visit_n=1,
    )
    record_step(
        "explain/gather_concept",
        kind="chain",
        result=StepResult(status="continue", next="explain/decide_concept"),
        ms=2.0,
        visit_key="chain:explain/gather_concept#deadbeef0001",
        fp="deadbeef0001",
        visit_n=1,
    )
    note_llm_on_current_frame(
        catfood=0.02,
        usage={"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
        prompt_chars=100,
    )
    snap = snapshot_trace()
    assert snap is not None
    assert snap["input"] == "夏普怎么算"
    assert len(snap["chains"]) == 2
    assert snap["chains"][0]["id"] == "nav/explain"
    assert snap["chains"][0]["visit_key"].startswith("nav:")
    last = snap["chains"][1]
    assert last["catfood"] == 0.02
    assert last["tokens"]["total_tokens"] == 15
    assert last["fp"] == "deadbeef0001"
    assert snap["catfood_total"] == 0.02


def test_debug_writes_chains_jsonl(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(clog, "lab_dir", lambda: tmp_path / "lab")
    monkeypatch.delenv(LAB_ENV, raising=False)
    monkeypatch.setenv(DEBUG_ENV, "1")

    begin_trace("扫描当前机会", session_id="s2", intent="work")
    record_step(
        "nav/work",
        kind="nav",
        result=StepResult(status="continue", next="work/scan"),
    )
    record_step(
        "work/scan",
        kind="chain",
        result=StepResult(status="done", output="ok"),
    )
    from core.modules.agent.core.infra.lab.chain_log import finish_and_log

    snap = finish_and_log()
    assert snap is not None
    path = tmp_path / "lab" / "chains.jsonl"
    assert path.is_file()
    line = path.read_text(encoding="utf-8").strip().splitlines()[-1]
    assert '"input": "扫描当前机会"' in line
    assert "nav/work" in line
    assert "work/scan" in line


def test_explain_run_fills_trace():
    out = explain_run("回测四步的原理是什么", session_id="e_trace")
    assert out.status == "done"
    log = get_trace()
    assert log is not None
    ids = [f.id for f in log.chains]
    assert ids[0] == "nav/explain"
    assert "explain/gather_concept" in ids
    assert "explain/reply" in ids
    assert all(f.visit_key and f.fp and f.visit_n >= 1 for f in log.chains)
    assert log.visit_counts


def test_work_scan_without_named_strategy_stops_at_scan(monkeypatch):
    """没点名策略时停在选策略，不借用数据更新，也不进入执行。"""
    import importlib

    presence = importlib.import_module(
        "core.modules.agent.core.intents.work.strategy_presence"
    )
    monkeypatch.setattr(presence, "resolve_scan_strategy_keys", lambda **_kwargs: [])
    out = work_run(
        "扫描当前机会",
        session_id="w_trace",
        extras={"deps_ready": False},
    )
    assert out.status == "done"
    log = get_trace()
    assert log is not None
    ids = [f.id for f in log.chains]
    assert ids[0] == "nav/work"
    assert "work/scan" in ids
    assert "work/data_renew" not in ids
    assert "work/scan_exec" not in ids
    assert "visit_counts" in (snapshot_trace() or {})


def test_visit_blocks_second_same_chain():
    from core.modules.agent.core.infra.loop.step import ChainStep
    from core.modules.agent.core.infra.loop.trace import run_traced
    from core.modules.agent.core.infra.loop.types import (
        DecidePolicy,
        StepContext,
        StepKind,
    )
    from typing import ClassVar, Mapping

    class _Once(ChainStep):
        id: ClassVar[str] = "test/once"
        kind: ClassVar[StepKind] = "chain"
        repeat_max: ClassVar[int] = 1

        def decide_policy(self) -> DecidePolicy:
            return "fixed"

        def tool_policy(self) -> Mapping[str, object]:
            return {"include": []}

        def run(self, ctx: StepContext) -> StepResult:
            return StepResult(status="done", output="ok", summary="once")

    begin_trace("same", session_id="loop")
    step = _Once()
    short: dict = {}
    ctx = StepContext(user_text="same", session_id="loop", short=short)
    first = run_traced(step, ctx)
    assert first.status == "done"
    short.update(first.short_patch or {})
    ctx2 = StepContext(user_text="same", session_id="loop", short=short)
    second = run_traced(step, ctx2)
    assert second.short_patch.get("visit_blocked") is True
    log = get_trace()
    assert log is not None
    assert log.chains[-1].visit_ok is False
    assert log.chains[-1].visit_key.startswith("chain:test/once#")

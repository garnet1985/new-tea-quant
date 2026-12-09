"""记忆门卫：够用/不够用双分支 + 抽取式管控。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.modules.agent_legacy.core.code.context import memory_gate as gate
from core.modules.agent_legacy.core.code.memory import session_store as store
from core.modules.agent_legacy.core.code.memory import task_memory as tm
from core.modules.agent_legacy.core.code.context.context_pack import load_compact_summary


@pytest.fixture()
def session_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "sessions"
    monkeypatch.setattr(store, "sessions_root", lambda: root)
    return root


def _write_turns(session_dir: Path, sid: str, n: int) -> None:
    path = store.session_directory(sid) / "transcript.jsonl"
    lines = []
    for i in range(n):
        lines.append(
            json.dumps(
                {"user": f"问题{i}", "reply": f"回答{i}", "channel": "t", "handoff": False},
                ensure_ascii=False,
            )
        )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_decide_branch_business_when_short(session_dir: Path) -> None:
    assert gate.decide_branch("g0") == gate.BRANCH_BUSINESS


def test_decide_branch_control_when_long_transcript(session_dir: Path) -> None:
    _write_turns(session_dir, "g1", 8)
    assert gate.decide_branch("g1") == gate.BRANCH_CONTROL


def test_prepare_turn_extractive_and_task_digest(
    session_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sid = "g2"
    _write_turns(session_dir, sid, 8)
    tm.ensure_worker_task(sid, goal="测压缩")
    monkeypatch.setattr(
        gate, "maybe_llm_compact", lambda *a, **k: False
    )
    out = gate.prepare_turn_memory(sid, provider_id="deepseek")
    assert out["branch"] == gate.BRANCH_CONTROL
    assert out["compacted"] is True
    assert out["method"] == "extractive"
    assert load_compact_summary(sid)
    task = tm.get_task(sid)
    assert task is not None
    assert task["working_digest"]
    # compact 后投影应带摘要（遗忘更早抽取堆叠）
    chars = gate.estimate_projection_chars(sid)
    assert chars > 0
    # archive 有副本
    arch = list((store.session_directory(sid) / "archive").glob("compact-*.md"))
    assert arch


def test_prepare_business_skips_compact(
    session_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    called = {"n": 0}

    def boom(*_a, **_k):
        called["n"] += 1
        return False

    monkeypatch.setattr(gate, "maybe_llm_compact", boom)
    out = gate.prepare_turn_memory("g3", provider_id="deepseek")
    assert out["branch"] == gate.BRANCH_BUSINESS
    assert out["compacted"] is False
    assert called["n"] == 0

"""Lab runs：开关与 JSONL 对照。"""

from __future__ import annotations

from pathlib import Path

import pytest

from core.modules.agent_legacy.constants import LAB_ENV
from core.modules.agent_legacy.core.code.lab import run_log as lab


@pytest.fixture()
def lab_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "agent"
    monkeypatch.setattr(lab, "lab_dir", lambda: root / "lab")
    monkeypatch.delenv(LAB_ENV, raising=False)
    return root / "lab"


def test_lab_disabled_by_default(lab_home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(LAB_ENV, raising=False)
    assert lab.lab_enabled() is False
    assert (
        lab.maybe_append_lab_run(
            question="x",
            billing={"ask_log": [], "ask_count": 0},
            result={"reply": "hi", "handoff": False, "catfood_spent": 0},
        )
        is None
    )
    assert not (lab_home / "runs.jsonl").exists()


def test_lab_env_writes_and_compare(
    lab_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(LAB_ENV, "1")
    assert lab.lab_enabled() is True
    billing_a = {
        "ask_count": 2,
        "ask_log": [
            {"intent": "navigate", "prompt_chars": 100, "reply_chars": 10},
            {"intent": "worker", "prompt_chars": 500, "reply_chars": 40},
        ],
        "catfood_spent": 0.12,
        "_route": {"kind": "work", "queue": ["work"], "source": "regex"},
    }
    id_a = lab.maybe_append_lab_run(
        question="帮我回测",
        session_id="s1",
        billing=billing_a,
        result={
            "reply": "好的" * 50,
            "handoff": True,
            "mode": "work",
            "catfood_spent": 0.12,
        },
    )
    assert id_a
    lab.tag_run("-1", "baseline")

    billing_b = {
        "ask_count": 1,
        "ask_log": [
            {"intent": "navigate", "prompt_chars": 80, "reply_chars": 8},
        ],
        "catfood_spent": 0.05,
        "_route": {"kind": "explain", "queue": ["explain"], "source": "model"},
    }
    id_b = lab.maybe_append_lab_run(
        question="回测是什么意思",
        billing=billing_b,
        result={"reply": "说明书", "handoff": False, "catfood_spent": 0.05},
    )
    assert id_b

    rows = lab.list_recent(5)
    assert len(rows) == 2
    assert rows[0]["tag"] == "baseline"
    assert rows[0]["llm_trace"]["ask_count"] == 2

    report = lab.compare_runs("baseline", "-1")
    assert report["ok"] is True
    assert report["delta"]["ask_count"] == -1
    assert "Δ asks=-1" in lab.format_compare(report)


def test_lab_sentinel_file(lab_home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(LAB_ENV, raising=False)
    lab_home.mkdir(parents=True)
    (lab_home / "enabled").write_text("", encoding="utf-8")
    assert lab.lab_enabled() is True

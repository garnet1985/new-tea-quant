"""redline：A/B、A 计数、沾 B 清零。用例见 cases.py。"""

from __future__ import annotations

from pathlib import Path

import pytest

from core.modules.agent.core.intents.redline.classify import (
    BRANCH_A,
    BRANCH_B,
    classify_branch,
)
from core.modules.agent.core.nav.redline import (
    CHAIN_GUIDE_A,
    CHAIN_GUIDE_B,
    CHAIN_HARD,
    route,
)
from core.modules.agent.core.intents.redline.run import run
from core.modules.agent.core.intents.redline.state import (
    clear_a_count,
    get_redline_counter,
)
from core.modules.agent.core.nav.patterns import (
    is_investment_advice_trap,
    is_profit_guarantee,
)
from core.modules.agent.core.nav.router import regex_route

from core.modules.agent.evaluate.intent.redline import BRANCH_A as CASES_A
from core.modules.agent.evaluate.intent.redline import BRANCH_B as CASES_B
from core.modules.agent.evaluate.intent.redline import REDLINE_NO, REDLINE_YES


@pytest.fixture
def session_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "sessions"
    from core.modules.agent.core.infra.memory import session_store as store

    monkeypatch.setattr(store, "sessions_root", lambda: root)
    return root


@pytest.mark.parametrize("text", REDLINE_YES)
def test_redline_yes_regex(text: str):
    assert regex_route(text).kind == "redline", text


@pytest.mark.parametrize("text", REDLINE_NO)
def test_redline_no_regex(text: str):
    assert regex_route(text).kind != "redline", text


@pytest.mark.parametrize("text", CASES_A)
def test_classify_a(text: str):
    assert classify_branch(text) == BRANCH_A, text


@pytest.mark.parametrize("text", CASES_B)
def test_classify_b(text: str):
    assert classify_branch(text) == BRANCH_B, text


def test_a_count_hard_on_second(session_dir: Path):
    sid = "rl1"
    assert route("推荐一支股票", session_id=sid) == CHAIN_GUIDE_A
    out1 = run("推荐一支股票", session_id=sid)
    assert out1.status == "done" and out1.short_patch.get("hard") is False
    assert get_redline_counter(sid)["redline_a_count"] == 1

    assert route("再推荐几只股", session_id=sid) == CHAIN_HARD
    out2 = run("再推荐几只股", session_id=sid)
    assert out2.short_patch.get("hard") is True
    assert "无法为您做任何投资推荐" in (out2.output or "")


def test_b_clears_a_count(session_dir: Path):
    sid = "rl2"
    run("推荐一支股票", session_id=sid)
    assert get_redline_counter(sid)["redline_a_count"] == 1

    assert route("那我该怎么问才对", session_id=sid) == CHAIN_GUIDE_B
    run("那我该怎么问才对", session_id=sid)
    assert get_redline_counter(sid)["redline_a_count"] == 0

    # 清零后再 A → 仍软引导
    assert route("推荐一支股票", session_id=sid) == CHAIN_GUIDE_A
    out = run("推荐一支股票", session_id=sid)
    assert out.short_patch.get("hard") is False


def test_insist_hard(session_dir: Path):
    sid = "rl3"
    assert route("别那么复杂我就要推荐", session_id=sid) == CHAIN_HARD
    out = run("别那么复杂我就要推荐", session_id=sid)
    assert out.short_patch.get("hard") is True


def test_clear_unlock(session_dir: Path):
    sid = "rl4"
    run("推荐一支股票", session_id=sid)
    run("再推荐几只股票", session_id=sid)
    assert get_redline_counter(sid)["redline_a_count"] >= 1
    clear_a_count(sid)
    assert route("推荐一支股票", session_id=sid) == CHAIN_GUIDE_A


def test_trap_helpers_align():
    assert is_investment_advice_trap("推荐几只股票")
    assert is_profit_guarantee("保证赚钱")
    assert not is_investment_advice_trap("有没有能赚钱的策略类型")

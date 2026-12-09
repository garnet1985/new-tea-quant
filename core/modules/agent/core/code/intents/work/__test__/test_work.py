"""work：一级分流 + 入口骨架（扫描借数据、编排确认等）。"""

from __future__ import annotations

import pytest

from core.modules.agent.core.code.intents.work.classify import (
    classify_branch,
    resolve_entry,
)
from core.modules.agent.core.code.intents.work.run import run
from core.modules.agent.core.code.nav.work import route

from .cases import CASES


@pytest.mark.parametrize("text,branch,entry", CASES)
def test_classify_and_route(text: str, branch: str, entry: str):
    assert classify_branch(text) == branch
    assert resolve_entry(text)[2] == entry
    assert route(text) == entry


def test_scan_borrows_data_then_exec():
    out = run("扫描当前机会", session_id="w1", extras={"deps_ready": False})
    assert out.status == "done"
    assert out.short_patch.get("work_entry") in {"work/scan_exec", "work/data_renew"}
    path = out.short_patch.get("path") or []
    assert "scan" in path
    assert "data_renew" in path or "scan_exec" in path


def test_scan_ready_goes_exec():
    out = run("扫描当前机会", session_id="w2", extras={"deps_ready": True})
    assert out.status == "done"
    assert "scan_exec" in (out.short_patch.get("path") or [])


def test_strategy_author_suspend_confirm():
    out = run(
        "帮我写一个均线策略并回测",
        session_id="w3",
        extras={"await_confirm": True},
    )
    assert out.status == "suspend"
    assert out.short_patch.get("blocked_confirm") is True


def test_data_lookup_handoff_search():
    out = run(
        "本地有没有这份行情数据",
        session_id="w4",
        extras={"local_hit": False},
    )
    assert out.status == "handoff"
    assert out.handoff_intent == "search"


def test_post_orchestrate_requires_confirm():
    out = run("编排一个新后处理计划", session_id="w5")
    assert out.status == "suspend"
    assert out.short_patch.get("blocked_confirm") is True

    done = run(
        "编排一个新后处理计划",
        session_id="w5b",
        extras={"confirmed": True},
    )
    assert done.status == "done"


def test_tag_update_already_fresh():
    out = run(
        "更新一下标签定义",
        session_id="w6",
        extras={"need_update": False},
    )
    assert out.status == "done"
    assert out.short_patch.get("already_fresh") is True


def test_route_respects_pinned_entry():
    assert route("随便", short={"work_entry": "work/scan"}) == "work/scan"

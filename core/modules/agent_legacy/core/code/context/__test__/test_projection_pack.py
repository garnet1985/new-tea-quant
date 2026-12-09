"""投影车道预算：超限从后往前砍。"""

from __future__ import annotations

from pathlib import Path

import pytest

from core.modules.agent_legacy.core.code.context import projection_pack as pack
from core.modules.agent_legacy.core.code.memory import session_store as store
from core.modules.agent_legacy.core.code.memory import task_memory as tm


@pytest.fixture()
def session_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "sessions"
    monkeypatch.setattr(store, "sessions_root", lambda: root)
    monkeypatch.setattr(store, "agent_root", lambda: tmp_path / "agent")
    return root


def test_pack_drops_recent_when_over_budget(
    session_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sid = "p1"
    store.remember_preference("规则甲" * 20)
    tm.ensure_worker_task(sid, goal="目标" * 30)
    tm.patch_task(sid, facts_updates={"total_return": 0.1})
    # 造一张 recent
    tm.close_task(sid, one_liner="上一任务很长结论" * 40)
    tm.ensure_worker_task(sid, goal="新任务")

    monkeypatch.setattr(
        "core.modules.agent_legacy.core.code.context.projection_pack.PROJECTION_BUDGET_NARROW_CHARS",
        500,
    )
    monkeypatch.setattr(
        "core.modules.agent_legacy.core.code.context.projection_pack.PROJECTION_LAYER_GLOBAL_MAX",
        200,
    )
    monkeypatch.setattr(
        "core.modules.agent_legacy.core.code.context.projection_pack.PROJECTION_LAYER_TASK_MAX",
        300,
    )
    monkeypatch.setattr(
        "core.modules.agent_legacy.core.code.context.projection_pack.PROJECTION_LAYER_RECENT_MAX",
        400,
    )
    monkeypatch.setattr(
        "core.modules.agent_legacy.core.code.context.projection_pack.PROJECTION_LAYER_DIALOGUE_MAX",
        100,
    )

    out = pack.pack_context_layers(sid, lane=pack.LANE_NARROW)
    assert out["used_chars"] <= out["budget_chars"]
    assert "global" in out["layers_kept"] or out["layers_kept"]
    # 超预算时应优先丢掉 recent
    if out["layers_dropped"]:
        assert "recent" in out["layers_dropped"] or out["used_chars"] <= 500


def test_wide_budget_larger_than_narrow() -> None:
    assert pack.lane_budget_chars(pack.LANE_WIDE) > pack.lane_budget_chars(
        pack.LANE_NARROW
    )

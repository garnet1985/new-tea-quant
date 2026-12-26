"""本地步骤：策略目录是否存在。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.modules.agent.core.intents.work.strategy_presence import (
    resolve_strategy_presence,
    strategy_key_from_task,
    strategy_presence_nudge,
)
from core.modules.agent.core.tools.strategy._strategy_key import strategy_dir_exists

_FIXTURE_KEY = "draft_presence_fixture"


@pytest.fixture()
def isolated_strategy(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    userspace = tmp_path / "userspace"
    strategies = userspace / "strategies"
    extension = userspace / "extension"
    folder = strategies / _FIXTURE_KEY
    folder.mkdir(parents=True)
    extension.mkdir(parents=True)
    (folder / "settings.py").write_text("settings = {}\n", encoding="utf-8")
    sims = folder / "results" / "simulations"
    sims.mkdir(parents=True)
    (sims / "meta.json").write_text(
        json.dumps({"registry": {"3": {"steps": {"enum": "ok"}}}}),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.path.get_userspace_root",
        lambda: userspace,
    )
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.path.get_strategies_root",
        lambda: strategies,
    )
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.path.get_extension_root",
        lambda: extension,
    )
    return _FIXTURE_KEY


def test_strategy_dir_exists_fixture(isolated_strategy: str) -> None:
    assert strategy_dir_exists(isolated_strategy) is True
    assert strategy_dir_exists("definitely_missing_strategy_xyz") is False


def test_resolve_from_task_binding(isolated_strategy: str) -> None:
    task = {
        "binding": {"strategy_key": isolated_strategy, "job": "price_factor"}
    }
    assert strategy_key_from_task(task) == isolated_strategy
    key, exists = resolve_strategy_presence(task=task)
    assert key == isolated_strategy
    assert exists is True


def test_presence_nudge_mentions_gate(tmp_path: Path) -> None:
    del tmp_path
    assert "禁止" in strategy_presence_nudge("k", exists=True)
    assert "create" in strategy_presence_nudge("k", exists=False)


def test_presence_nudge_stage_hint() -> None:
    nudge = strategy_presence_nudge("k", exists=True, stage="validated")
    assert "任务进度" in nudge
    assert "stage=validated" in nudge
    assert "start_strategy_job" in nudge
    # 未知 stage 不追加进度行
    plain = strategy_presence_nudge("k", exists=True)
    assert "任务进度" not in plain


def test_reported_stage_does_not_demand_reread() -> None:
    nudge = strategy_presence_nudge(
        "k", exists=True, result_version="3", stage="reported"
    )
    assert "已经交付" in nudge
    assert "立刻 `read_report`" not in nudge
    fresh = strategy_presence_nudge("k", exists=True, result_version="3")
    assert "立刻 `read_report`" in fresh


def test_latest_simulation_version_fixture(isolated_strategy: str) -> None:
    from core.modules.agent.core.intents.work.strategy_presence import (
        latest_simulation_version,
    )

    ver = latest_simulation_version(isolated_strategy)
    assert ver == "3"
    nudge = strategy_presence_nudge(
        isolated_strategy, exists=True, result_version=ver
    )
    assert "本地结果" in nudge
    assert "read_report" in nudge

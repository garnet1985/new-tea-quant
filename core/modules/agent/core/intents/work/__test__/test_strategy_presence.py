"""本地步骤：策略目录是否存在。"""

from __future__ import annotations

from pathlib import Path

from core.modules.agent.core.intents.work.strategy_presence import (
    resolve_strategy_presence,
    strategy_key_from_task,
    strategy_presence_nudge,
)
from core.modules.agent.core.tools.strategy._strategy_key import strategy_dir_exists


def test_strategy_dir_exists_draft_1312() -> None:
    assert strategy_dir_exists("draft_20261210_1312") is True
    assert strategy_dir_exists("definitely_missing_strategy_xyz") is False


def test_resolve_from_task_binding() -> None:
    task = {
        "binding": {"strategy_key": "draft_20261210_1312", "job": "price_factor"}
    }
    assert strategy_key_from_task(task) == "draft_20261210_1312"
    key, exists = resolve_strategy_presence(task=task)
    assert key == "draft_20261210_1312"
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


def test_latest_simulation_version_draft_1312() -> None:
    from core.modules.agent.core.intents.work.strategy_presence import (
        latest_simulation_version,
    )
    # 读真实 userspace 数据：只断言「非空正整数版本」，不钉死具体号（数据会增长）
    ver = latest_simulation_version("draft_20261210_1312")
    assert ver.isdigit() and int(ver) >= 1
    nudge = strategy_presence_nudge(
        "draft_20261210_1312", exists=True, result_version=ver
    )
    assert "本地结果" in nudge
    assert "read_report" in nudge

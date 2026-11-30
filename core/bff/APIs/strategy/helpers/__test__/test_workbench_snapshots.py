"""BFF workbench snapshot：只测门面转发 + result_report hydrate。"""

from __future__ import annotations

from unittest.mock import patch

from core.bff.APIs.strategy.helpers.formatting import workbench_snapshot_to_message
from core.bff.APIs.strategy.helpers.workbench_snapshots import WorkbenchSnapshots


def test_parse_version_id():
    assert WorkbenchSnapshots.parse_version_id("v3") == 3
    assert WorkbenchSnapshots.parse_version_id("12") == 12
    assert WorkbenchSnapshots.parse_version_id("v0") is None
    assert WorkbenchSnapshots.parse_version_id("") is None


@patch(
    "core.bff.APIs.strategy.helpers.workbench_snapshots.Strategy.fetch_workbench_latest"
)
@patch(
    "core.bff.APIs.strategy.helpers.workbench_snapshots.hydrate_workbench_result_report"
)
def test_fetch_latest_hydrates_result_report(mock_hydrate, mock_fetch):
    mock_fetch.return_value = {
        "version": 2,
        "result_report": {"price": {"path": "/tmp/x"}},
        "step_status": {"price": {"done": True}},
    }
    mock_hydrate.return_value = {"price": {"path": "/tmp/x", "hydrated": True}}

    row = WorkbenchSnapshots.fetch_latest("demo/x")
    assert row is not None
    assert row["result_report"]["price"]["hydrated"] is True
    mock_hydrate.assert_called_once()
    assert mock_hydrate.call_args.kwargs["workbench_version"] == 2
    msg = workbench_snapshot_to_message(row)
    assert msg["step_status"]["price"]["done"] is True


@patch(
    "core.bff.APIs.strategy.helpers.workbench_snapshots.Strategy.fetch_workbench_by_version"
)
@patch(
    "core.bff.APIs.strategy.helpers.workbench_snapshots.hydrate_workbench_result_report",
    side_effect=lambda name, rr, workbench_version=0: rr,
)
def test_fetch_by_version_forwards(_hydrate, mock_fetch):
    mock_fetch.return_value = {"version": 3, "result_report": {}}
    row = WorkbenchSnapshots.fetch_by_version("demo/x", 3)
    assert row["version"] == 3
    mock_fetch.assert_called_once_with("demo/x", 3)


@patch(
    "core.bff.APIs.strategy.helpers.workbench_snapshots.Strategy.list_workbench_versions",
    return_value=[{"version_id": "v1"}],
)
def test_list_dropdown_forwards(mock_list):
    assert WorkbenchSnapshots.list_dropdown("demo/x", limit=5) == [
        {"version_id": "v1"}
    ]
    mock_list.assert_called_once_with("demo/x", limit=5)


@patch(
    "core.bff.APIs.strategy.helpers.workbench_snapshots.Strategy.workbench_ui_flags",
    return_value={"has_persisted_snapshot": True},
)
def test_ui_flags_forwards(mock_flags):
    flags = WorkbenchSnapshots.ui_flags("demo/x", {"version": 1})
    assert flags["has_persisted_snapshot"] is True
    mock_flags.assert_called_once()


@patch(
    "core.bff.APIs.strategy.helpers.workbench_snapshots.Strategy.fetch_workbench_latest",
    return_value=None,
)
def test_fetch_latest_missing(_mock):
    assert WorkbenchSnapshots.fetch_latest("missing") is None

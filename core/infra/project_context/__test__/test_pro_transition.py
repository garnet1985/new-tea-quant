"""变成 pro 时只清一次假定截止日。"""

import json

from core.infra.project_context import ProjectContext
from core.infra.project_context.core.pro_transition import note_pro_transition


def _paths(tmp_path, monkeypatch) -> None:
    prefs = tmp_path / "prefs"
    config = tmp_path / "config"
    monkeypatch.setattr(ProjectContext.path, "get_user_prefs_root", lambda: prefs)
    data_path = config / "data" / "data.json"
    monkeypatch.setattr(ProjectContext.path, "get_data_config_path", lambda: data_path)
    data_path.parent.mkdir(parents=True)
    data_path.write_text(
        json.dumps({"assumed_latest_completed_trading_date": "20251231"}) + "\n",
        encoding="utf-8",
    )


def test_first_sight_of_pro_does_not_clear(tmp_path, monkeypatch) -> None:
    _paths(tmp_path, monkeypatch)
    assert note_pro_transition(True) is None
    data = json.loads((tmp_path / "config" / "data" / "data.json").read_text(encoding="utf-8"))
    assert data["assumed_latest_completed_trading_date"] == "20251231"


def test_upgrade_clears_once_and_downgrade_keeps_it_empty(tmp_path, monkeypatch) -> None:
    _paths(tmp_path, monkeypatch)
    assert note_pro_transition(False) is None
    assert note_pro_transition(True) == "20251231"
    data = json.loads((tmp_path / "config" / "data" / "data.json").read_text(encoding="utf-8"))
    assert data["assumed_latest_completed_trading_date"] is None
    assert note_pro_transition(True) is None
    assert note_pro_transition(False) is None
    data = json.loads((tmp_path / "config" / "data" / "data.json").read_text(encoding="utf-8"))
    assert data["assumed_latest_completed_trading_date"] is None
    (tmp_path / "config" / "data" / "data.json").write_text(
        json.dumps({"assumed_latest_completed_trading_date": "20260102"}) + "\n",
        encoding="utf-8",
    )
    assert note_pro_transition(True) == "20260102"

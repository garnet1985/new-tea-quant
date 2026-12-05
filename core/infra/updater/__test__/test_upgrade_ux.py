"""Updater.ux / upgrade_ux 单元测试。"""

from __future__ import annotations

from pathlib import Path

import pytest

from core.infra.updater import Updater
from core.infra.updater.core import upgrade_ux as ux

pytestmark = pytest.mark.force_run


def test_session_roundtrip(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(ux, "_repo_root", lambda: tmp_path)
    monkeypatch.setattr(ux, "_update_cache_dir", lambda _root=None: tmp_path / "cache")

    saved = Updater.ux.save_session(
        route="/strategy-design/demo",
        strategy_key="demo",
        target_version="0.6.1",
    )
    assert saved["route"] == "/strategy-design/demo"
    assert saved["pending_completion_message"] is True

    loaded = Updater.ux.load_session()
    assert loaded is not None
    assert loaded["strategy_key"] == "demo"

    # 有未完成 marker 时不 consume
    (tmp_path / "cache").mkdir(parents=True, exist_ok=True)
    (tmp_path / "cache" / ux.MARKER_FILE).write_text(
        '{"stage":"deps","target_version":"0.6.1"}\n', encoding="utf-8"
    )
    assert Updater.ux.consume_completion() is None

    (tmp_path / "cache" / ux.MARKER_FILE).unlink()
    consumed = Updater.ux.consume_completion()
    assert consumed is not None
    assert consumed["route"] == "/strategy-design/demo"
    assert Updater.ux.load_session() is None


def test_status_phases(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(ux, "_repo_root", lambda: tmp_path)
    monkeypatch.setattr(ux, "_update_cache_dir", lambda _root=None: tmp_path / "cache")
    cache = tmp_path / "cache"
    cache.mkdir(parents=True)
    (cache / ux.MARKER_FILE).write_text(
        '{"stage":"migrated","from_version":"0.6.0","target_version":"0.6.1"}\n',
        encoding="utf-8",
    )
    status = Updater.ux.status()
    assert status["in_progress"] is True
    assert status["progress_ui_ready"] is True
    assert status["phase_id"] == "migrated"
    states = {p["id"]: p["state"] for p in status["phases"]}
    assert states["switching"] == "done"
    assert states["deps"] == "done"
    assert states["migrated"] == "active"


def test_facade_ux_methods():
    for name in (
        "probe",
        "status",
        "save_session",
        "load_session",
        "clear_session",
        "consume_completion",
        "start",
        "preferred_ui_entry_path",
    ):
        assert callable(getattr(Updater.ux, name))


def test_prepare_upgrade_child_env_defaults(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(ux, "_repo_root", lambda: tmp_path)
    monkeypatch.delenv("NTQ_UPDATE_KILL_CMD", raising=False)
    monkeypatch.delenv("NTQ_UPDATE_START_PROGRESS_UI_CMD", raising=False)
    monkeypatch.delenv("NTQ_LAUNCHER_SKIP_INSTALL", raising=False)
    monkeypatch.delenv("NTQ_UI_DEV", raising=False)
    (tmp_path / "launcher.py").write_text("# stub\n", encoding="utf-8")

    env = ux.prepare_upgrade_child_env(tmp_path, base={"PATH": "/usr/bin"})
    assert "release_ui_listen_ports" in env["NTQ_UPDATE_KILL_CMD"]
    assert "launcher.py" in env["NTQ_UPDATE_START_PROGRESS_UI_CMD"]
    assert "-d" not in env["NTQ_UPDATE_START_PROGRESS_UI_CMD"]
    assert env["NTQ_LAUNCHER_SKIP_INSTALL"] == "1"

    env_dev = ux.prepare_upgrade_child_env(
        tmp_path, base={"PATH": "/usr/bin", "NTQ_UI_DEV": "1"}
    )
    assert "-d" in env_dev["NTQ_UPDATE_START_PROGRESS_UI_CMD"]


def test_preferred_ui_entry_path(tmp_path: Path, monkeypatch):
    monkeypatch.setattr(ux, "_repo_root", lambda: tmp_path)
    monkeypatch.setattr(ux, "_update_cache_dir", lambda _root=None: tmp_path / "cache")
    assert Updater.ux.preferred_ui_entry_path(fallback="/strategy-design") == "/strategy-design"

    cache = tmp_path / "cache"
    cache.mkdir(parents=True)
    (cache / ux.MARKER_FILE).write_text(
        '{"stage":"deps","target_version":"0.6.1"}\n', encoding="utf-8"
    )
    assert Updater.ux.preferred_ui_entry_path(fallback="/strategy-design") == "/update"

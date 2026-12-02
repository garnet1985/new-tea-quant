"""handoff marker / updater 备份回滚。"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_ORCH = Path(__file__).resolve().parent.parent


def _load(name: str, file_name: str):
    path = _ORCH / file_name
    upd = str(_ORCH)
    if upd not in sys.path:
        sys.path.insert(0, upd)
    mod_name = f"ntq_updater_{name}_handoff_test"
    spec = importlib.util.spec_from_file_location(mod_name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_marker_roundtrip_and_stage_reached(tmp_path: Path, monkeypatch):
    hh = _load("handoff", "handoff.py")
    monkeypatch.setattr(hh.helper, "update_bundle_dir", lambda _root: tmp_path / "update")

    m = hh.UpgradeMarker(target_version="0.6.1", stage="probed")
    hh.save_marker(tmp_path, m)
    loaded = hh.load_marker(tmp_path)
    assert loaded is not None
    assert loaded.target_version == "0.6.1"
    assert not hh.stage_reached(loaded, "downloaded")
    hh.advance_stage(tmp_path, loaded, "downloaded")
    assert hh.stage_reached(loaded, "downloaded")
    assert not hh.stage_reached(loaded, "updater_replaced")


def test_backup_replace_restore_updater(tmp_path: Path, monkeypatch):
    hh = _load("handoff", "handoff.py")
    monkeypatch.setattr(
        hh.helper, "update_bundle_dir", lambda _root: tmp_path / ".ntq" / "update"
    )

    repo = tmp_path / "repo"
    updater = repo / "userspace" / "system" / "updater"
    updater.mkdir(parents=True)
    (updater / "pipeline.py").write_text("# old\n", encoding="utf-8")
    (updater / "helper.py").write_text("# old-helper\n", encoding="utf-8")

    staging = tmp_path / "staging"
    orch = staging / "core" / "infra" / "updater" / "core" / "orchestrator"
    orch.mkdir(parents=True)
    (orch / "pipeline.py").write_text("# new\n", encoding="utf-8")
    (orch / "helper.py").write_text("# new-helper\n", encoding="utf-8")
    (orch / "run_apply.py").write_text("# run\n", encoding="utf-8")

    monkeypatch.setattr(hh, "userspace_updater_dir", lambda _r: updater)

    backup = hh.backup_userspace_updater(repo)
    assert (backup / "pipeline.py").read_text(encoding="utf-8") == "# old\n"

    written = hh.replace_userspace_updater_from_staging(repo, staging)
    assert any(p.endswith("pipeline.py") for p in written)
    assert (updater / "pipeline.py").read_text(encoding="utf-8") == "# new\n"

    hh.restore_userspace_updater(repo, backup)
    assert (updater / "pipeline.py").read_text(encoding="utf-8") == "# old\n"


def test_semver_ge():
    helper = _load("helper", "helper.py")
    assert helper.semver_ge("0.5.0", "0.5.0")
    assert helper.semver_ge("0.6.0", "0.5.0")
    assert not helper.semver_ge("0.4.9", "0.5.0")

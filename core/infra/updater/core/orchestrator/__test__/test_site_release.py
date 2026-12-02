"""官网发版探测契约。"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

_ORCH = Path(__file__).resolve().parent.parent


def _load(name: str, file_name: str):
    path = _ORCH / file_name
    upd = str(_ORCH)
    if upd not in sys.path:
        sys.path.insert(0, upd)
    mod_name = f"ntq_updater_{name}_test"
    spec = importlib.util.spec_from_file_location(mod_name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_parse_release_probe_accepts_zip_alias():
    sr = _load("site_release", "site_release.py")
    probe = sr.parse_release_probe(
        {
            "version": "0.6.2",
            "min_upgrade_from": "0.6.1",
            "zip": "https://example.test/ntq.zip",
            "sha256": "abc",
        }
    )
    assert probe.version == "0.6.2"
    assert probe.min_upgrade_from == "0.6.1"
    assert probe.zip_url == "https://example.test/ntq.zip"
    assert probe.sha256 == "abc"


def test_parse_release_probe_requires_min_upgrade_from():
    sr = _load("site_release", "site_release.py")
    with pytest.raises(sr.ReleaseProbeError):
        sr.parse_release_probe(
            {"version": "0.6.2", "zip_url": "https://example.test/ntq.zip"}
        )


def test_assert_min_upgrade_from_rejects_too_old():
    sr = _load("site_release", "site_release.py")
    with pytest.raises(sr.MinUpgradeFromError):
        sr.assert_local_meets_min_upgrade_from("0.6.0", "0.6.1")
    sr.assert_local_meets_min_upgrade_from("0.6.1", "0.6.1")
    sr.assert_local_meets_min_upgrade_from("0.6.2", "0.6.1")


def test_fetch_release_probe_from_fixture(tmp_path: Path, monkeypatch):
    sr = _load("site_release", "site_release.py")
    fixture = tmp_path / "probe.json"
    fixture.write_text(
        json.dumps(
            {
                "version": "0.7.0",
                "min_upgrade_from": "0.6.0",
                "zip_url": "https://example.test/a.zip",
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("NTQ_UPDATE_FORCE_PROBE_JSON", str(fixture))
    probe = sr.fetch_release_probe(tmp_path)
    assert probe.version == "0.7.0"
    assert probe.zip_url.endswith("a.zip")


def test_release_latest_url_override(monkeypatch):
    sr = _load("site_release", "site_release.py")
    monkeypatch.setenv("NTQ_RELEASE_LATEST_URL", "http://127.0.0.1:9/custom")
    assert sr.release_latest_url() == "http://127.0.0.1:9/custom"

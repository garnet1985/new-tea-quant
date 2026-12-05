"""Modules conf GET/PUT."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from core.bff.app import create_app
from core.infra.ai.conf import clear_cache, defaults


@pytest.fixture()
def client(tmp_path, monkeypatch):
    userspace_config = tmp_path / "system" / "config"
    userspace_config.mkdir(parents=True)

    monkeypatch.setattr(
        "core.infra.project_context.core.path_manager.PathManager.get_user_config_root",
        staticmethod(lambda: userspace_config),
    )
    clear_cache()
    app = create_app()
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c, userspace_config
    clear_cache()


def test_get_ai_conf_defaults(client):
    c, _ = client
    res = c.get("/api/v1/modules/infra.ai/conf")
    assert res.status_code == 200
    values = res.get_json()["message"]["values"]
    assert "timeout_seconds" in values
    assert "max_tokens" in values
    assert "temperature" in values


def test_put_ai_conf_writes_userspace(client):
    c, userspace_config = client
    res = c.put(
        "/api/v1/modules/infra.ai/conf",
        json={"values": {"max_tokens": 512, "temperature": 0.5}},
    )
    assert res.status_code == 200
    values = res.get_json()["message"]["values"]
    assert values["max_tokens"] == 512
    assert values["temperature"] == 0.5

    path = Path(userspace_config) / "modules" / "infra.ai.yaml"
    assert path.is_file()
    disk = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert disk["max_tokens"] == 512

    clear_cache()
    merged = defaults()
    assert merged["max_tokens"] == 512
    assert merged["temperature"] == 0.5


def test_put_rejects_unknown_key(client):
    c, _ = client
    res = c.put(
        "/api/v1/modules/infra.ai/conf",
        json={"values": {"nope": 1}},
    )
    assert res.status_code == 400
    assert res.get_json()["message"]["code"] == "unknown_keys"

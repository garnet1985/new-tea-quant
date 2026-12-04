"""Modules slots / catalog API."""

from __future__ import annotations

import pytest

from core.bff.app import create_app


@pytest.fixture()
def client():
    app = create_app()
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


def test_settings_nav_slot_ok(client):
    res = client.get("/api/v1/modules/slots/settings_nav")
    assert res.status_code == 200
    body = res.get_json()
    assert body["status"] == "ok"
    msg = body["message"]
    assert msg["slot_id"] == "settings_nav"
    assert isinstance(msg["items"], list)


def test_settings_content_requires_section(client):
    res = client.get("/api/v1/modules/slots/settings_content")
    assert res.status_code == 400
    assert res.get_json()["message"]["code"] == "section_required"


def test_settings_content_ai_from_infra_ai(client, tmp_path, monkeypatch):
    from core.infra.locale import Locale

    prefs_file = tmp_path / "locale.json"
    monkeypatch.setattr(
        "core.infra.locale.core.prefs.prefs_path",
        lambda: prefs_file,
    )
    Locale.reload()
    Locale.set_lang("zh_hans")

    res = client.get("/api/v1/modules/slots/settings_content?section=ai")
    assert res.status_code == 200
    msg = res.get_json()["message"]
    assert msg["section"] == "ai"
    ids = [it["id"] for it in msg["items"]]
    assert "infra.ai.intro" in ids
    assert "infra.ai.complete_defaults" in ids
    intro = next(it for it in msg["items"] if it["id"] == "infra.ai.intro")
    assert intro["ui"]["title"] == "补全默认值"
    form = next(it for it in msg["items"] if it["id"] == "infra.ai.complete_defaults")
    keys = [c["key"] for c in form["ui"]["children"]]
    assert keys == ["timeout_seconds", "max_tokens", "temperature"]
    assert form["ui"]["children"][0]["label"] == "超时（秒）"


def test_unknown_slot_404(client):
    res = client.get("/api/v1/modules/slots/nope")
    assert res.status_code == 404


def test_catalog_lists_modules(client):
    res = client.get("/api/v1/modules/catalog")
    assert res.status_code == 200
    modules = res.get_json()["message"]["modules"]
    names = {m["name"] for m in modules}
    assert "infra.ai" in names
    assert "bff" in names
    assert "infra.module_manager" in names


def test_enabled_rejects_system(client):
    res = client.put("/api/v1/modules/infra.ai/enabled", json={"enabled": False})
    assert res.status_code == 403
    assert res.get_json()["message"]["code"] == "module_not_custom"


def test_disable_preview_system_module(client):
    res = client.get("/api/v1/modules/infra.ai/disable-preview")
    assert res.status_code == 200
    msg = res.get_json()["message"]
    assert msg["module"] == "infra.ai"
    # ntq_external（custom）依赖 infra.ai → 会出现在 cascade；本模块仍在末尾
    assert msg["will_disable"][-1] == "infra.ai"
    assert "modules.ntq_external" in msg["cascade"]
    assert msg["requires_confirm"] is True


def test_settings_content_feedback_has_no_internal_tunables(client):
    res = client.get("/api/v1/modules/slots/settings_content?section=feedback")
    assert res.status_code == 200
    ids = [it["id"] for it in res.get_json()["message"]["items"]]
    assert "infra.trace.tunables" not in ids


def test_settings_content_system_has_no_internal_tunables(client):
    res = client.get("/api/v1/modules/slots/settings_content?section=system")
    assert res.status_code == 200
    ids = [it["id"] for it in res.get_json()["message"]["items"]]
    assert "infra.job_pipeline.tunables" not in ids
    assert "infra.progress.tunables" not in ids

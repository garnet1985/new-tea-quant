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


def test_settings_content_ai_has_no_protocol_demo(client):
    """产品设置页暂不挂 infra.ai complete 演示贡献（slots 文件仍保留供日后产品化）。"""
    res = client.get("/api/v1/modules/slots/settings_content?section=ai")
    assert res.status_code == 200
    msg = res.get_json()["message"]
    assert msg["section"] == "ai"
    ids = [it["id"] for it in msg["items"]]
    assert "infra.ai.intro" not in ids
    assert "infra.ai.complete_defaults" not in ids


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


def test_catalog_localizes_module_copy(client, monkeypatch):
    from core.infra.locale import Locale

    monkeypatch.setattr(Locale, "get_lang", classmethod(lambda cls: "en"))
    Locale.reload()
    res = client.get("/api/v1/modules/catalog")
    assert res.status_code == 200
    modules = res.get_json()["message"]["modules"]
    agent = next(m for m in modules if m["name"] == "modules.agent_legacy")
    assert agent["display_title"] == "Your AI assistant"
    assert "AI agent" in agent["description"]
    Locale.reload()


def test_catalog_settings_href_for_exposed_modules(client):
    res = client.get("/api/v1/modules/catalog")
    assert res.status_code == 200
    modules = {m["name"]: m for m in res.get_json()["message"]["modules"]}
    assert modules["infra.ai"]["settings_href"] == "/settings/ai"
    assert modules["modules.agent_legacy"]["settings_href"] == "/settings/agent"
    assert "settings_href" not in modules["infra.module_manager"]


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

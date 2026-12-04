import pytest

from core.bff.app import create_app
from core.infra.locale import Locale


@pytest.fixture()
def client():
    app = create_app()
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


def test_get_locale(client, tmp_path, monkeypatch):
    prefs = tmp_path / "locale.json"
    monkeypatch.setattr(
        "core.infra.locale.core.prefs.prefs_path",
        lambda: prefs,
    )
    Locale.reload()
    Locale.set_lang("zh_hans")

    res = client.get("/api/v1/locale")
    assert res.status_code == 200
    msg = res.get_json()["message"]
    assert msg["lang"] == "zh_hans"
    codes = [row["code"] for row in msg["available"]]
    assert codes == ["zh_hans", "en"]
    hans = next(row for row in msg["available"] if row["code"] == "zh_hans")
    assert hans["flag"] == "cn"
    en = next(row for row in msg["available"] if row["code"] == "en")
    assert en["flag"] == "gb"


def test_put_locale(client, tmp_path, monkeypatch):
    prefs = tmp_path / "locale.json"
    monkeypatch.setattr(
        "core.infra.locale.core.prefs.prefs_path",
        lambda: prefs,
    )
    Locale.reload()

    res = client.put("/api/v1/locale", json={"lang": "en"})
    assert res.status_code == 200
    assert res.get_json()["message"]["lang"] == "en"
    assert Locale.get_lang() == "en"


def test_put_locale_requires_lang(client):
    res = client.put("/api/v1/locale", json={})
    assert res.status_code == 400
    assert res.get_json()["message"]["code"] == "lang_required"


def test_get_locale_messages_prefix(client, tmp_path, monkeypatch):
    prefs = tmp_path / "locale.json"
    monkeypatch.setattr(
        "core.infra.locale.core.prefs.prefs_path",
        lambda: prefs,
    )
    Locale.reload()
    Locale.set_lang("zh_hans")

    res = client.get("/api/v1/locale/messages?prefix=ui.settings.")
    assert res.status_code == 200
    msg = res.get_json()["message"]
    assert msg["lang"] == "zh_hans"
    assert msg["prefix"] == "ui.settings."
    messages = msg["messages"]
    assert messages["ui.settings.nav.system"] == "安装与维护"
    assert messages["ui.settings.nav.membership"] == "会员"
    assert messages["ui.settings.page.title"] == "设置"
    assert messages["ui.settings.slot.save"] == "保存模块配置"

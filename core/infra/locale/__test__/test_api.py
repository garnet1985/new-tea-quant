from core.infra.locale import Locale


def test_facade_exports():
    assert Locale.__name__ == "Locale"


def test_t_fallback_to_en_and_key(tmp_path, monkeypatch):
    prefs = tmp_path / "prefs"
    prefs.mkdir()
    monkeypatch.setattr(
        "core.infra.locale.core.prefs.prefs_path",
        lambda: prefs / "locale.json",
    )
    Locale.reload()
    Locale.set_lang("de")
    # de 包不存在 → 回 en
    assert Locale.t("infra.locale.module_title") == "Locale"
    assert Locale.t("definitely.missing.key") == "definitely.missing.key"


def test_zh_hans_messages(tmp_path, monkeypatch):
    prefs = tmp_path / "prefs"
    prefs.mkdir()
    monkeypatch.setattr(
        "core.infra.locale.core.prefs.prefs_path",
        lambda: prefs / "locale.json",
    )
    Locale.reload()
    Locale.set_lang("zh-Hans")
    assert Locale.t("infra.ai.settings.intro_title") == "补全默认值"
    Locale.set_lang("en")
    assert Locale.t("infra.ai.settings.intro_title") == "Completion defaults"


def test_messages_prefix(tmp_path, monkeypatch):
    prefs = tmp_path / "prefs"
    prefs.mkdir()
    monkeypatch.setattr(
        "core.infra.locale.core.prefs.prefs_path",
        lambda: prefs / "locale.json",
    )
    Locale.reload()
    Locale.set_lang("zh-Hans")
    bag = Locale.messages(prefix="ui.settings.nav.")
    assert bag["ui.settings.nav.system"] == "安装与维护"
    assert all(key.startswith("ui.settings.nav.") for key in bag)

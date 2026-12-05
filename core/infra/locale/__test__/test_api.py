from core.infra.locale import Locale


def test_facade_exports():
    assert Locale.__name__ == "Locale"


def test_t_missing_shows_marker_not_other_lang(tmp_path, monkeypatch):
    from core.infra.locale.constants import missing_message_key

    prefs = tmp_path / "prefs"
    prefs.mkdir()
    monkeypatch.setattr(
        "core.infra.locale.core.prefs.prefs_path",
        lambda: prefs / "locale.json",
    )
    Locale.reload()
    Locale.set_lang("de")
    # de 包不存在 → 不静默回中文，显示缺失标记
    assert Locale.t("infra.locale.module_title") == missing_message_key(
        "infra.locale.module_title"
    )
    assert Locale.t("definitely.missing.key") == missing_message_key(
        "definitely.missing.key"
    )


def test_messages_bag_is_current_lang_only(tmp_path, monkeypatch):
    prefs = tmp_path / "prefs"
    prefs.mkdir()
    monkeypatch.setattr(
        "core.infra.locale.core.prefs.prefs_path",
        lambda: prefs / "locale.json",
    )
    Locale.reload()
    Locale.set_lang("en")
    bag = Locale.messages(prefix="infra.ai.settings.")
    # en 包有的 key 应为英文；不得因缺 en 而掺进中文表
    assert bag.get("infra.ai.settings.intro_title") == "Completion defaults"


def test_ui_lang_codes_zh_hans_first():
    codes = Locale.ui_lang_codes()
    assert codes[0] == "zh_hans"
    assert "en" in codes


def test_zh_hans_messages(tmp_path, monkeypatch):
    prefs = tmp_path / "prefs"
    prefs.mkdir()
    monkeypatch.setattr(
        "core.infra.locale.core.prefs.prefs_path",
        lambda: prefs / "locale.json",
    )
    Locale.reload()
    Locale.set_lang("zh_hans")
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
    Locale.set_lang("zh_hans")
    bag = Locale.messages(prefix="ui.settings.nav.")
    assert bag["ui.settings.nav.system"] == "安装与维护"
    assert all(key.startswith("ui.settings.nav.") for key in bag)

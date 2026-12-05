from core.infra.locale.core.system_lang import (
    detect_system_lang,
    map_system_tag_to_product_lang,
)
from core.infra.locale.core import prefs as locale_prefs


def test_map_system_tag_chinese_variants():
    assert map_system_tag_to_product_lang("zh_CN.UTF-8") == "zh_hans"
    assert map_system_tag_to_product_lang("zh-Hans") == "zh_hans"
    assert map_system_tag_to_product_lang("zh_TW") == "zh_hans"
    assert map_system_tag_to_product_lang("zh") == "zh_hans"


def test_map_system_tag_english_and_unknown():
    assert map_system_tag_to_product_lang("en_US.UTF-8") == "en"
    assert map_system_tag_to_product_lang("en") == "en"
    assert map_system_tag_to_product_lang("de_DE") is None
    assert map_system_tag_to_product_lang("C") is None


def test_default_lang_uses_detection(monkeypatch, tmp_path):
    prefs_file = tmp_path / "locale.json"
    monkeypatch.setattr(locale_prefs, "prefs_path", lambda: prefs_file)
    monkeypatch.setattr(
        "core.infra.locale.core.system_lang.detect_system_lang",
        lambda: "zh_hans",
    )
    assert locale_prefs.default_lang() == "zh_hans"
    assert locale_prefs.get_lang() == "zh_hans"
    assert not prefs_file.exists()


def test_default_lang_stays_zh_hans_on_english_os(monkeypatch, tmp_path):
    """英文系统不自动把产品默认切成 en；兜底仍是中文。"""
    prefs_file = tmp_path / "locale.json"
    monkeypatch.setattr(locale_prefs, "prefs_path", lambda: prefs_file)
    monkeypatch.setattr(
        "core.infra.locale.core.system_lang.detect_system_lang",
        lambda: "en",
    )
    assert locale_prefs.default_lang() == "zh_hans"
    assert locale_prefs.get_lang() == "zh_hans"


def test_set_lang_overrides_system_default(monkeypatch, tmp_path):
    prefs_file = tmp_path / "locale.json"
    monkeypatch.setattr(locale_prefs, "prefs_path", lambda: prefs_file)
    monkeypatch.setattr(
        "core.infra.locale.core.system_lang.detect_system_lang",
        lambda: "zh_hans",
    )
    assert locale_prefs.get_lang() == "zh_hans"
    locale_prefs.set_lang("en")
    monkeypatch.setattr(
        "core.infra.locale.core.system_lang.detect_system_lang",
        lambda: "zh_hans",
    )
    assert locale_prefs.get_lang() == "en"


def test_detect_reads_lang_env(monkeypatch):
    monkeypatch.setenv("LC_ALL", "")
    monkeypatch.setenv("LC_MESSAGES", "")
    monkeypatch.setenv("LANGUAGE", "")
    monkeypatch.setenv("LANG", "zh_CN.UTF-8")
    monkeypatch.setattr(
        "core.infra.locale.core.system_lang._windows_locale_tags",
        lambda: [],
    )
    monkeypatch.setattr(
        "core.infra.locale.core.system_lang._python_locale_tags",
        lambda: [],
    )
    assert detect_system_lang() == "zh_hans"

import json

from core.infra.locale import Locale


def test_set_lang_roundtrip(tmp_path, monkeypatch):
    prefs_file = tmp_path / "locale.json"
    monkeypatch.setattr(
        "core.infra.locale.core.prefs.prefs_path",
        lambda: prefs_file,
    )
    Locale.reload()
    assert Locale.set_lang("zh_hans") == "zh_hans"
    assert Locale.get_lang() == "zh_hans"
    data = json.loads(prefs_file.read_text(encoding="utf-8"))
    assert data["lang"] == "zh_hans"

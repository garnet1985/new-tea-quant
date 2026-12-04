"""loc / LocalizedText / settings load·write round-trip."""

from __future__ import annotations

import pprint
from pathlib import Path

from core.infra.locale import (
    LocalizedText,
    loc,
    resolve_localized,
    tree_has_localized,
)
from core.modules.strategy.core.services.package.settings_loader import (
    load_settings_dict_from_folder,
)


def test_plain_string_unchanged():
    assert resolve_localized("hello") == "hello"
    assert resolve_localized({"a": "b"}) == {"a": "b"}


def test_loc_resolve_and_default():
    text = loc(zh_hans="中文", en="English", default="zh_hans")
    assert isinstance(text, LocalizedText)
    assert text.resolve("zh_hans") == "中文"
    assert text.resolve("en") == "English"
    assert text.resolve("de") == "中文"
    assert text.resolve("zh-Hans") == "中文"


def test_loc_repr_round_trip_source():
    text = loc(zh_hans="中文", en="English", default="zh_hans")
    src = repr(text)
    assert src.startswith("loc(")
    assert "zh_hans=" in src and "en=" in src
    ns = {"loc": loc}
    restored = eval(src, ns)  # noqa: S307 — controlled fixture
    assert restored.resolve("en") == "English"


def test_load_settings_injects_loc(tmp_path: Path):
    folder = tmp_path / "demo"
    folder.mkdir()
    (folder / "settings.py").write_text(
        "from core.infra.locale import loc\n"
        "settings = {\n"
        "  'is_enabled': True,\n"
        "  'meta': {\n"
        "    'key': 'x',\n"
        "    'display_name': loc(zh_hans='中', en='EN', default='zh_hans'),\n"
        "  },\n"
        "  'simulation': {'execution': {'mode': 'entity_based'}},\n"
        "}\n",
        encoding="utf-8",
    )
    loaded = load_settings_dict_from_folder(folder, strategy_key="x")
    name = loaded["meta"]["display_name"]
    assert isinstance(name, LocalizedText)
    assert name.resolve("en") == "EN"
    assert tree_has_localized(loaded)
    literal = pprint.pformat(loaded, width=88, sort_dicts=False)
    assert "loc(" in literal

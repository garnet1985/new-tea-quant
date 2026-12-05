from core.infra.locale.constants import canonicalize_lang


def test_canonicalize_lang_lowercase_underscore():
    assert canonicalize_lang("zh-Hans") == "zh_hans"
    assert canonicalize_lang("zh_Hans") == "zh_hans"
    assert canonicalize_lang("ZH_HANT") == "zh_hant"
    assert canonicalize_lang(" en ") == "en"

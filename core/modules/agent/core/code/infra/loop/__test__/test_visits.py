"""visit 计数 + 指纹。"""

from __future__ import annotations

from core.modules.agent.core.code.infra.loop.visits import (
    can_visit,
    chain_visit_key,
    check_and_record,
    fingerprint,
    nav_visit_key,
    tool_visit_key,
    visit_count,
)


def test_nav_and_chain_keys_distinct():
    assert nav_visit_key("nav/search", "search/web_search").startswith("nav:")
    assert chain_visit_key("search/web_search").startswith("chain:")
    fp = fingerprint({"q": "a"})
    assert chain_visit_key("search/web_search", fp).endswith(fp)


def test_repeat_max_and_new_fingerprint():
    short: dict = {}
    key = chain_visit_key("search/web_search", fingerprint({"q": "a"}))
    ok, _, patch = check_and_record(short, key, repeat_max=1)
    assert ok
    short.update(patch)
    ok2, reason, _ = check_and_record(short, key, repeat_max=1)
    assert not ok2 and "超限" in reason

    key_b = chain_visit_key("search/web_search", fingerprint({"q": "b"}))
    ok3, _, patch3 = check_and_record(short, key_b, repeat_max=1)
    assert ok3
    short.update(patch3)
    assert visit_count(short, key_b) == 1


def test_repeat_max_allows_probe():
    short: dict = {}
    key = nav_visit_key("nav/search", "search/local_lookup")
    for _ in range(3):
        ok, _, patch = check_and_record(short, key, repeat_max=3)
        assert ok
        short.update(patch)
    ok, reason = can_visit(short, key, repeat_max=3)
    assert not ok and "超限" in reason


def test_tool_key_stable():
    a = tool_visit_key("web_search", fingerprint({"q": "x"}))
    b = tool_visit_key("web_search", fingerprint({"q": "x"}))
    assert a == b

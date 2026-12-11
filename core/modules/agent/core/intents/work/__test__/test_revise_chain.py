"""已执行策略的改条件封闭链。"""

from __future__ import annotations

import pytest

from core.modules.agent.core.intents.work.revise_chain import (
    parse_revise_decision,
    run_revise,
)


def test_parse_keeps_patch_over_ask() -> None:
    parsed = parse_revise_decision(
        '{"patch": {"core": {"amount_ratio": 0.8}}, "ask": "要改成 0.8 吗"}'
    )
    assert parsed == {"patch": {"core": {"amount_ratio": 0.8}}}


def test_parse_ask_when_no_change() -> None:
    parsed = parse_revise_decision('{"ask": "要放宽放量倍数还是均线周期？"}')
    assert parsed == {"ask": "要放宽放量倍数还是均线周期？"}
    assert parse_revise_decision('{"patch": {"is_enabled": false}}') == {}


def test_ask_does_not_touch_files(monkeypatch: pytest.MonkeyPatch) -> None:
    import core.modules.agent.core.intents.work.revise_chain as revise

    monkeypatch.setattr(revise, "load_strategy_rules", lambda key: "rules")
    monkeypatch.setattr(
        revise, "decide_revision", lambda **_k: {"ask": "放宽哪一条阈值？"}
    )

    def boom(*_a, **_k):
        raise AssertionError("追问不应写盘或开跑")

    monkeypatch.setattr(revise, "_apply", boom)
    monkeypatch.setattr(revise, "_start", boom)
    out = run_revise(
        session_id="s",
        key="demo/ma",
        user_text="可以适当放宽条件",
        provider_id="deepseek",
    )
    assert out["reply"] == "放宽哪一条阈值？"
    assert out["tools_seen"] == []


def test_validate_failure_retries_once(monkeypatch: pytest.MonkeyPatch) -> None:
    import core.modules.agent.core.intents.work.revise_chain as revise

    monkeypatch.setattr(revise, "load_strategy_rules", lambda key: "rules")
    calls = {"decide": 0, "apply": 0}

    def fake_decide(**kwargs):
        calls["decide"] += 1
        if kwargs.get("error"):
            assert "hooks 未通过" in kwargs["error"]
            assert kwargs.get("howto") == "howto"
            return {"patch": {"core": {"amount_ratio": 0.5}}}
        return {"patch": {"core": {"amount_ratio": 0.8}}}

    def fake_apply(_sid, _key, decision):
        calls["apply"] += 1
        return {"ok": True, "error": "", "tools_seen": []}

    def fake_validate(_sid, _key):
        if calls["apply"] == 1:
            return {
                "ok": False,
                "error": "hooks 未通过",
                "tools_seen": [{"tool": "strategy_ops", "ok": False, "action": "validate"}],
            }
        return {"ok": True, "error": "", "tools_seen": []}

    def fake_start(_sid, _key, _job):
        return {"ok": True, "error": "", "status": "running", "tools_seen": []}

    monkeypatch.setattr(revise, "decide_revision", fake_decide)
    monkeypatch.setattr(revise, "_apply", fake_apply)
    monkeypatch.setattr(revise, "_validate", fake_validate)
    monkeypatch.setattr(revise, "_start", fake_start)
    monkeypatch.setattr(revise, "_howto", lambda: "howto")
    out = run_revise(
        session_id="s",
        key="demo/ma",
        user_text="放宽",
        provider_id="deepseek",
    )
    assert calls["decide"] == 2
    assert calls["apply"] == 2
    assert "重新开跑" in out["reply"]


def test_second_failure_stops(monkeypatch: pytest.MonkeyPatch) -> None:
    import core.modules.agent.core.intents.work.revise_chain as revise

    monkeypatch.setattr(revise, "load_strategy_rules", lambda key: "rules")
    calls = {"decide": 0}

    def fake_decide(**kwargs):
        calls["decide"] += 1
        return {"strategy_py": "class StrategyHooks: pass"}

    monkeypatch.setattr(revise, "decide_revision", fake_decide)
    monkeypatch.setattr(
        revise,
        "_apply",
        lambda *_a, **_k: {"ok": True, "error": "", "tools_seen": []},
    )
    monkeypatch.setattr(
        revise,
        "_validate",
        lambda *_a, **_k: {
            "ok": False,
            "error": "仍未通过",
            "tools_seen": [],
        },
    )
    monkeypatch.setattr(revise, "_howto", lambda: "howto")
    out = run_revise(
        session_id="s",
        key="demo/ma",
        user_text="放宽",
        provider_id="deepseek",
    )
    assert calls["decide"] == 2
    assert "仍未通过" in out["reply"]
    assert "read_file" not in out["reply"]

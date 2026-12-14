"""新策略草稿改名后再跑；已有策略的计划只读 settings。"""

from __future__ import annotations

from pathlib import Path

import pytest

from core.modules.agent.core.intents.work.strategy_plan import (
    absorb_plan_words,
    discard_draft,
    is_draft_key,
    normalize_plan_patch,
    open_draft,
    plan_card,
    plan_patch_from_text,
    promote_draft,
    sweep_other_drafts,
)


@pytest.fixture()
def strategies_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "strategies"
    root.mkdir()
    template = tmp_path / "empty_strategy"
    template.mkdir()
    (template / "settings.py").write_text(
        "settings = {\n"
        '    "is_enabled": False,\n'
        '    "meta": {"key": "empty_strategy", "display_name": "空白"},\n'
        '    "goal": {"expiration": {"fixed_window_in_days": 30, "mode": "open_day"}},\n'
        '    "portfolio": {"initial_capital": 1000000, "allocation": {"mode": "equal_capital"}},\n'
        "}\n",
        encoding="utf-8",
    )
    (template / "strategy.py").write_text("# template\n", encoding="utf-8")
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.path.get_strategies_root",
        lambda: root,
    )
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.path.get_strategy_scaffold_template",
        lambda: template,
    )
    return root


def test_existing_settings_fill_the_plan_card(strategies_root: Path) -> None:
    folder = strategies_root / "dual_ma"
    folder.mkdir()
    (folder / "settings.py").write_text(
        "settings = {\n"
        '    "is_enabled": True,\n'
        '    "meta": {"key": "dual_ma", "display_name": "双均线",\n'
        '            "details": {"entry": ["短均线上穿长均线"]}},\n'
        '    "data": {"base": {"data_key": "stock.kline.daily"}},\n'
        '    "portfolio": {"initial_capital": 1000000, "allocation": {"mode": "equal_capital"}},\n'
        "}\n",
        encoding="utf-8",
    )
    card = plan_card("dual_ma")
    assert "双均线" in card
    assert "dual_ma" in card
    assert "短均线上穿长均线" in card
    assert "stock.kline.daily" in card
    assert "1000000" in card
    assert "等额资金" in card


def test_plan_card_fills_dates_data_tags_and_risk() -> None:
    card = plan_card(
        "draft_ma",
        settings={
            "meta": {
                "key": "draft_ma",
                "display_name": "空白策略模板",
                "details": {"entry": ["回到三年低点附近就买入"]},
            },
            "data": {
                "base": {
                    "data_key": "stock.kline.daily",
                    "indicators": ["均线"],
                }
            },
            "simulation": {
                "execution": {"start_date": "", "end_date": ""},
                "risk_control": {
                    "skip_enter_when": ["st"],
                    "force_exit_when": ["st"],
                },
            },
            "portfolio": {
                "initial_capital": 50000,
                "allocation": {"mode": "equal_capital"},
            },
        },
    )
    assert "空白策略模板" not in card
    assert "回到三年低点附近就买入" in card
    assert "有数据的全部时间" in card
    assert "stock.kline.daily（含均线）" in card
    assert "{数据}" not in card
    assert "{开始日期}" not in card
    assert "使用标签" not in card
    tagged = plan_card(
        "draft_ma",
        settings={"meta": {"key": "draft_ma", "display_name": "双均线"}, "tags": ["低价"]},
    )
    assert "使用标签" in tagged
    assert "低价" in tagged
    assert "不投资 ST" in card
    assert "立刻清仓" in card
    assert "50000" in card


def test_blank_entry_cannot_run(strategies_root: Path) -> None:
    from core.modules.agent.core.intents.work.strategy_plan import trade_logic_gap

    created = open_draft("ma")
    assert "买入卖出" in trade_logic_gap(created["key"])
    folder = strategies_root / "dual_ma"
    folder.mkdir()
    (folder / "settings.py").write_text(
        "settings = {\n"
        '    "is_enabled": True,\n'
        '    "meta": {"key": "dual_ma", "display_name": "双均线",\n'
        '            "details": {"entry": ["短均线上穿长均线"]}},\n'
        "}\n",
        encoding="utf-8",
    )
    assert trade_logic_gap("dual_ma") == ""


def test_timestamp_draft_promotes_to_a_legal_name(strategies_root: Path) -> None:
    folder = strategies_root / "draft_20261214_0954"
    folder.mkdir()
    (folder / "settings.py").write_text(
        "settings = {\n"
        '    "is_enabled": False,\n'
        '    "meta": {"key": "draft_20261214_0954", "display_name": "三年低点"},\n'
        "}\n",
        encoding="utf-8",
    )
    promoted = promote_draft("draft_20261214_0954")
    assert promoted["ok"] is True
    assert promoted["key"] == "s_20261214_0954"
    assert (strategies_root / "s_20261214_0954" / "settings.py").is_file()


def test_model_names_the_draft(
    strategies_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = strategies_root / "draft_20261214_0954"
    folder.mkdir()
    (folder / "settings.py").write_text(
        "settings = {\n"
        '    "is_enabled": False,\n'
        '    "meta": {"key": "draft_20261214_0954", "display_name": "空白策略模板",\n'
        '            "details": {"entry": ["回到三年低点附近就买入"]}},\n'
        "}\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(
        "core.modules.agent.core.intents.work.strategy_plan.plan_patch_from_text",
        lambda *_a, **_k: {
            "display_name": "三年低点",
            "key": "three_year_low",
            "entry": ["回到三年低点附近就买入"],
        },
    )
    filled = absorb_plan_words("draft_20261214_0954", "回到三年低点附近就买入", provider_id="local")
    assert filled["key"] == "draft_three_year_low"
    card = plan_card(filled["key"])
    assert "三年低点" in card
    assert "draft_three_year_low" in card
    assert "在 is_opportunity" not in card
    promoted = promote_draft(filled["key"])
    assert promoted["ok"] is True
    assert promoted["key"] == "three_year_low"


def test_spoken_conditions_are_written_into_the_draft(
    strategies_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    created = open_draft("ma")
    monkeypatch.setattr(
        "core.modules.agent.core.intents.work.strategy_plan.plan_patch_from_text",
        lambda *_a, **_k: {"entry": ["短均线上穿长均线"], "stop_loss": -0.08},
    )
    filled = absorb_plan_words(created["key"], "短均线上穿，止损 8%", provider_id="local")
    assert filled["wrote"] is True
    card = plan_card(created["key"])
    assert "短均线上穿长均线" in card
    assert "8% 清仓" in card
    text = (strategies_root / "draft_ma" / "settings.py").read_text(encoding="utf-8")
    assert "'is_enabled': False" in text


def test_existing_strategy_keeps_the_file_until_confirm(
    strategies_root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = strategies_root / "dual_ma"
    folder.mkdir()
    original = (
        "settings = {\n"
        '    "is_enabled": True,\n'
        '    "meta": {"key": "dual_ma", "display_name": "双均线"},\n'
        '    "goal": {"stop_loss": {"stages": [{"ratio": -0.1, "close_invest": True}]}},\n'
        "}\n"
    )
    (folder / "settings.py").write_text(original, encoding="utf-8")
    monkeypatch.setattr(
        "core.modules.agent.core.intents.work.strategy_plan.plan_patch_from_text",
        lambda *_a, **_k: {"stop_loss": -0.08},
    )
    filled = absorb_plan_words("dual_ma", "止损改成 8%", provider_id="local")
    assert filled["wrote"] is False
    assert (folder / "settings.py").read_text(encoding="utf-8") == original
    assert "8% 清仓" in plan_card("dual_ma", settings=filled["settings"])
    assert "10% 清仓" in plan_card("dual_ma")


def test_model_reply_keeps_only_plan_fields(monkeypatch: pytest.MonkeyPatch) -> None:
    import core.modules.agent.core.infra.llm.complete as complete

    monkeypatch.setattr(
        complete,
        "ask",
        lambda *_a, **_k: '{"entry":["短均线上穿长均线"],"stop_loss":8,"nope":1}',
    )
    patch = plan_patch_from_text("止损 8%", provider_id="local")
    assert patch == {"entry": ["短均线上穿长均线"], "stop_loss": -0.08}
    assert normalize_plan_patch({"hold_days": 0, "start_date": "2020-1-1"}) == {}


def test_confirm_renames_draft_and_drops_other_unrun_drafts(strategies_root: Path) -> None:
    first = open_draft("ma")
    second = open_draft("rsi")
    assert first["key"] == "draft_ma"
    assert is_draft_key(second["key"])
    (strategies_root / "draft_old" / "results").mkdir(parents=True)
    (strategies_root / "draft_old" / "settings.py").write_text(
        'settings = {"is_enabled": False, "meta": {"key": "draft_old"}}\n',
        encoding="utf-8",
    )
    (strategies_root / "draft_old" / "results" / "ran.txt").write_text("x", encoding="utf-8")
    promoted = promote_draft("draft_ma")
    assert promoted["ok"] is True
    assert promoted["key"] == "ma"
    assert (strategies_root / "ma" / "settings.py").is_file()
    assert not (strategies_root / "draft_ma").exists()
    removed = sweep_other_drafts()
    assert "draft_rsi" in removed
    assert (strategies_root / "draft_old").is_dir()
    assert discard_draft("draft_old") is False

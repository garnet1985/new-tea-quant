"""C1：worker system 按 kind 挂 pack；run 白名单不含搜网/探查。"""

from __future__ import annotations

from core.modules.agent.core.intents.work.system_prompt import (
    load_worker_packs,
    worker_system_prompt,
)
from core.modules.agent.core.intents.work_lanes import resolve_allowlist
from core.modules.agent.core.tools.tool_catalog import ToolCatalog


def test_run_allowlist_skips_research_and_probe() -> None:
    allow = resolve_allowlist("strategy", "run.price_factor")
    assert "start_strategy_job" in allow
    assert "read_report" in allow
    assert "web_search" not in allow
    assert "search_knowledge" not in allow
    assert "list_indicators" not in allow
    assert "handoff_work" in allow


def test_ideate_keeps_probe_and_research() -> None:
    allow = resolve_allowlist("strategy", "ideate")
    assert "strategy_ops" not in allow
    assert "list_indicators" in allow
    assert "web_search" in allow


def test_prompt_packs_differ_by_kind() -> None:
    plan = load_worker_packs("strategy", "ideate")
    run = load_worker_packs("strategy", "run.price_factor")
    assert "测试计划" in plan
    assert "策略编写" not in plan
    assert "报告写作" in run
    assert "测试计划" not in run


def test_author_pack_injects_hooks_and_settings_cards() -> None:
    author = load_worker_packs("strategy", "author")
    assert "策略编写" in author
    assert "How-to 短目录" in author
    assert "`hooks`" in author or "hooks" in author
    assert "策略钩子短卡" in author
    assert "策略 settings 短卡" in author
    assert "is_opportunity(self, ctx, records)" in author
    assert "禁止 `len(records)`" in author
    assert "不是 `has_opportunity`" in author
    assert "china_a_stock" in author
    assert "goal" in author and "ratio" in author


def test_run_prompt_smaller_than_full_investigate() -> None:
    catalog = ToolCatalog()
    run_allow = set(resolve_allowlist("strategy", "run.price_factor"))
    inv_allow = set(resolve_allowlist("strategy", "investigate"))
    run_prompt = worker_system_prompt(
        catalog,
        allowed_tool_names=run_allow,
        work_lane="strategy",
        work_kind="run.price_factor",
    )
    inv_prompt = worker_system_prompt(
        catalog,
        allowed_tool_names=inv_allow,
        work_lane="strategy",
        work_kind="investigate",
    )
    assert len(run_prompt) < len(inv_prompt)
    assert len(run_prompt) < 12_000
    assert "## 策略测试计划" not in run_prompt
    assert "报告写作" in run_prompt
    assert len(run_allow) < len(inv_allow)

"""prompt_loader loads content/ md sections."""

from __future__ import annotations

from core.modules.agent_legacy.core.code.executor.explain.prompt import (
    arch_system_prompt,
    wiki_system_prompt,
)
from core.modules.agent_legacy.core.code.executor.shared.prompt_loader import (
    content_root,
    load_nudge,
    load_prompt,
    load_reply,
)
from core.modules.agent_legacy.core.code.executor.worker.prompt import worker_system_prompt
from core.modules.agent_legacy.core.code.tools.tool_catalog import ToolCatalog


def test_load_redlines_and_replies() -> None:
    redlines = load_prompt("global/redlines.md")
    assert "New Tea Quant" in redlines
    assert "茶叶" in redlines
    assert content_root().name == "content"
    intro = load_reply("intro")
    assert "New Tea Quant" in intro
    assert load_reply("unknown")
    assert "没太听懂" in load_reply("unknown")
    assert load_reply("chat")
    assert "我在呢" in load_reply("chat")
    refuse = load_reply("redline_refuse")
    assert "无法为您做任何投资推荐" in refuse
    assert "保证盈利" in refuse
    hard = load_reply("redline_hard")
    assert "无法为您做任何投资推荐" in hard
    assert "新茶都能做些什么" in hard
    assert load_prompt("global/session_preamble.md")
    assert load_reply("arch_unavailable")
    assert load_prompt("specific/nav/classifier.md")


def test_worker_and_guide_prompts_assemble() -> None:
    from core.modules.agent_legacy.core.code.executor.shared.prompt_common import (
        product_identity_text,
    )

    identity = product_identity_text()
    assert "职责·能做" in identity
    assert "职责·不做" in identity
    assert "禁止" in identity and "能力清单" in identity
    slim = product_identity_text(include_can_do=False)
    assert "## 职责·能做" not in slim
    assert "## 职责·不做" in slim
    catalog = ToolCatalog()
    worker = worker_system_prompt(catalog)
    assert "执行代理" in worker
    assert "create_strategy" in worker
    assert "New Tea Quant" in worker
    assert "## 职责·能做" not in worker
    assert "能力清单" in worker or "禁止" in worker
    wiki = wiki_system_prompt(catalog, docs_excerpt="摘录测试")
    assert "新茶" in wiki and "找答案" in wiki
    assert "摘录测试" in wiki
    assert "New Tea Quant" in arch_system_prompt()


def test_nudges() -> None:
    assert "机会数为 0" in load_nudge("worker", "zero_opportunity")
    assert "策略 A/B/C" in load_nudge("explain", "fabricated_strategy")
    assert "能力清单" in load_nudge("worker", "identity_dump")
    reroute = load_nudge(
        "worker",
        "reroute_tried",
        variables={"tool": "list_dir", "args": "{}", "tried": "ok=true"},
    )
    assert "换路线" in reroute or "search_files" in reroute

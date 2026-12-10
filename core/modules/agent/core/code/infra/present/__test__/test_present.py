"""present 阶段：scenario 解析与透传 / 套模版。"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from core.modules.agent.core.code.infra.present import present as present_mod
from core.modules.agent.core.code.infra.present.present import (
    conclusion_already_presentable,
    conclusion_for_model,
    resolve_present_scenario,
    run_present,
    template_for_model,
)


def test_resolve_backtest_price_needs_tool_and_intent() -> None:
    tools = [{"tool": "read_report", "ok": True, "kind": "execution", "layer": "price"}]
    assert resolve_present_scenario("帮我总结一下价格层", tools) == "backtest_price"
    assert resolve_present_scenario("帮我总结一下价格层", []) is None
    assert (
        resolve_present_scenario(
            "随便聊聊",
            [{"tool": "read_report", "ok": True, "kind": "execution", "layer": "price"}],
        )
        is None
    )
    # 作业话术 + 已读报告 → 即使没说「总结」也可 present
    assert resolve_present_scenario("帮我回测一下", tools) == "backtest_price"
    assert (
        resolve_present_scenario(
            "帮我总结",
            [{"tool": "read_report", "ok": True, "kind": "execution", "layer": "portfolio"}],
        )
        == "backtest_portfolio"
    )
    assert (
        resolve_present_scenario(
            "帮我总结一下机会盘点",
            [{"tool": "read_report", "ok": True, "kind": "execution", "layer": "enum"}],
        )
        == "backtest_enum"
    )


def test_resolve_scan_attribution_and_entity_into_price() -> None:
    scan = [{"tool": "read_report", "ok": True, "kind": "scan"}]
    assert resolve_present_scenario("扫描结果怎么样", scan) == "backtest_scan"
    assert resolve_present_scenario("帮我总结一下", scan) == "backtest_scan"

    attr = [{"tool": "read_report", "ok": True, "kind": "attribution"}]
    assert resolve_present_scenario("止盈止损对照怎么样", attr) == "backtest_attribution"
    assert resolve_present_scenario("帮我解读一下", attr) == "backtest_attribution"

    # 实体工具无单独 scenario：并进价格模版
    entity = [{"tool": "list_strategy_entities", "ok": True}]
    assert resolve_present_scenario("哪些股贡献大", entity) == "backtest_price"
    assert (
        resolve_present_scenario(
            "帮我看看报告",
            [{"tool": "read_report", "ok": True, "kind": "entity"}],
        )
        == "backtest_price"
    )

    # 用户只要原文 → 跳过内置 present
    assert (
        resolve_present_scenario(
            "只要原文，不要排版",
            [{"tool": "read_report", "ok": True, "kind": "execution", "layer": "price"}],
        )
        is None
    )


def test_run_present_passthrough_without_scenario() -> None:
    assert run_present(
        conclusion="原样结论",
        scenario=None,
        provider_id="deepseek",
    ) == "原样结论"


def test_present_skips_llm_when_already_formatted(monkeypatch) -> None:
    calls: List[Dict[str, Any]] = []

    def fake_ask(*_a: Any, **_k: Any) -> str:
        calls.append({"hit": True})
        return "不应调用"

    monkeypatch.setattr(present_mod, "ask", fake_ask)
    body = (
        "## 价格回测\n\n"
        "> 结论：这段偏弱。\n\n"
        "```metrics\n"
        "胜率 | 42%\n"
        "```\n"
    )
    assert conclusion_already_presentable(body) is True
    out = run_present(
        conclusion=body,
        scenario="backtest_price",
        provider_id="ntq",
    )
    assert out == body.strip()
    assert calls == []


def test_template_and_conclusion_clip_for_model() -> None:
    long_preamble = "# 前言\n" + ("说明。" * 200) + "\n## 输出骨架\n#### 一句话总览\n"
    clipped = template_for_model(long_preamble)
    assert clipped.startswith("## 输出骨架")
    assert "一句话总览" in clipped
    assert "前言" not in clipped
    fat = "x" * 8_000
    slim = conclusion_for_model(fat)
    assert len(slim) < len(fat)
    assert "工作结论已截断" in slim


def test_run_present_calls_ask_with_template(monkeypatch) -> None:
    calls: List[Dict[str, Any]] = []

    def fake_ask(
        messages: List[Dict[str, str]],
        *,
        provider_id: str,
        max_tokens: int = 0,
        timeout_seconds: Optional[float] = None,
        extra_body: Any = None,
        ntq_phase: str = "",
        ntq_intent: Optional[str] = None,
        billing: Any = None,
    ) -> str:
        calls.append(
            {
                "messages": messages,
                "provider_id": provider_id,
                "ntq_phase": ntq_phase,
                "ntq_intent": ntq_intent,
            }
        )
        return "格式化后的报告"

    monkeypatch.setattr(present_mod, "ask", fake_ask)
    out = run_present(
        conclusion="胜率 0.55，共 10 笔",
        scenario="backtest_price",
        provider_id="ntq",
    )
    assert out == "格式化后的报告"
    assert len(calls) == 1
    assert calls[0]["ntq_phase"] == "act"
    assert calls[0]["ntq_intent"] == "present"
    blob = "\n".join(m["content"] for m in calls[0]["messages"])
    assert "backtest_price" in blob
    assert "胜率 0.55" in blob
    assert "一句话总览" in blob


def test_run_present_fallback_on_ask_error(monkeypatch) -> None:
    def boom(*_a: Any, **_k: Any) -> str:
        raise RuntimeError("network")

    monkeypatch.setattr(present_mod, "ask", boom)
    assert (
        run_present(
            conclusion="兜底结论",
            scenario="backtest_price",
            provider_id="ntq",
        )
        == "兜底结论"
    )

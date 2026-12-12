"""Debug 口令：整句命中才跳过模型，在对话里打出空的显示模版。

只在 debug 打开时生效（``ProjectContext.is_debug()``，或已有的
``NTQ_AGENT_DEBUG`` / lab 开关）。口令是封闭全集，不是意图分类。
格子里只放 ``{字段}``，方便在当前气泡里看样式。
后续加预览，在 ``_PHRASES`` 里登记整句即可。
"""

from __future__ import annotations

import re
from typing import List, Optional, Sequence, Tuple

from core.modules.agent.core.infra.present.present_metrics import PRESENT_METRICS

# 整句 → 预览种类。report 用 PRESENT_METRICS 的 scenario；plan / strategy 单独拼。
_PHRASES: Tuple[Tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"^扫描结果模版$"), "backtest_scan"),
    (re.compile(r"^扫描报告模版$"), "backtest_scan"),
    (re.compile(r"^回测计划模版$"), "plan"),
    (re.compile(r"^策略计划模版$"), "plan"),
    (re.compile(r"^机会盘点报告模版$"), "backtest_enum"),
    (re.compile(r"^价格回测报告模版$"), "backtest_price"),
    (re.compile(r"^投资模拟报告模版$"), "backtest_portfolio"),
    (re.compile(r"^策略回测报告模版$"), "strategy_report"),
)

_STRATEGY_LAYERS = ("backtest_enum", "backtest_price", "backtest_portfolio")


def debug_template_reply(text: str) -> Optional[str]:
    """命中则返回可被对话渲染的空模版；未开 debug 或对不上口令则 ``None``。"""
    if not _debug_on():
        return None
    raw = str(text or "").strip()
    if not raw:
        return None
    kind = ""
    for pattern, key in _PHRASES:
        if pattern.fullmatch(raw):
            kind = key
            break
    if not kind:
        return None
    if kind == "plan":
        return _plan_preview()
    if kind == "strategy_report":
        return _strategy_report_preview()
    if kind == "backtest_scan":
        return _scan_preview()
    return _report_preview(kind)


def _debug_on() -> bool:
    from core.infra.project_context import ProjectContext

    if ProjectContext.is_debug():
        return True
    try:
        from core.modules.agent.core.infra.lab.chain_log import debug_enabled

        return bool(debug_enabled())
    except Exception:
        return False


def _scan_preview() -> str:
    """空模版预览走「发现了机会」这一支，格子留着。N 为 0 时用另一句、不带表。"""
    return _scan_report(found=True)


def _scan_report(*, found: bool) -> str:
    lines = ["## 扫描报告", ""]
    if not found:
        lines.append("很遗憾，今天没有发现任何满足您的策略的机会。")
        return "\n".join(lines)
    lines.extend([
        "以下是您在{扫描日期}机会扫描的结果，共使用{M}个策略在市场上发现 {N} 个机会",
        "",
        "| 策略名 | 机会总数 |",
        "| --- | --- |",
        "| {策略名} | {机会总数} |",
        "",
        "[到扫描页面查看发现机会的细节](/scan)",
    ])
    return "\n".join(lines)


def _report_preview(scenario: str) -> str:
    spec = PRESENT_METRICS.get(scenario)
    if not spec:
        return ""
    return _section(str(spec["h2"]), spec["highlight"]).strip()


def _strategy_report_preview() -> str:
    parts = [
        "## 策略回测报告",
        "",
        "**{策略名}** 在 **{开始日期}** 至 **{结束日期}** 期间，共做了 **{交易笔数}** 笔交易。",
        "",
    ]
    for scenario in _STRATEGY_LAYERS:
        spec = PRESENT_METRICS.get(scenario)
        if not spec:
            continue
        parts.append(_section(str(spec["h2"]), spec["highlight"]))
    return "\n".join(parts).strip()


def _section(title: str, metrics: Sequence[dict]) -> str:
    lines = [
        f"## {title}",
        "",
        "#### 一句话总览",
        "",
        "> 结论：{一句话}",
        "",
        "#### 关键结果",
        "",
        "```metrics",
    ]
    for metric in metrics:
        label = str(metric.get("label") or metric.get("key") or "").strip()
        key = str(metric.get("key") or "").strip()
        hint = str(metric.get("hint") or "").strip()
        if not label or not key:
            continue
        row = f"{label} | {{{key}}}"
        if hint:
            row = f"{row} | {hint}"
        lines.append(row)
    lines.extend([
        "```",
        "",
        "#### 推论",
        "",
        "1. {确定能说的}",
        "2. {可能的原因}",
        "3. {下一步}",
        "",
    ])
    return "\n".join(lines)


def _plan_preview() -> str:
    lines: List[str] = [
        "## 策略计划",
        "",
        "以下是为您草拟的{策略名}策略的执行计划",
        "",
        "策略名：{策略名}，唯一标识：{key}",
        "",
        "#### 入场条件",
        "",
        "- {入场条件}",
        "- {入场条件}",
        "",
        "#### 目标股票",
        "",
        "- {全市场} ｜ {采样} ｜ {板块}",
        "",
        "#### 策略目标",
        "",
        "止盈：",
        "- {止盈}",
        "- {止盈}",
        "",
        "止损：",
        "- {止损}",
        "- {止损}",
        "",
        "最长持有时间：{持有天数}个交易日｜自然日",
        "",
        "#### 使用数据",
        "",
        "- {数据}（含指标）",
        "- {数据}",
        "",
        "#### 使用标签",
        "",
        "- {标签}",
        "",
        "#### 资金设置",
        "",
        "- 初始资金 {初始资金}",
        "- 选股方式 {选股方式}",
        "",
        "#### 风险管理",
        "",
        "- {不投资ST}",
        "- 股票变成ST立刻清仓",
        "",
        "如果您觉得可以请告诉我执行，如果您还需要改什么地方，请告诉我位置和您想改的值。",
        "",
        "[下一步]",
        "按照计划执行",
    ]
    return "\n".join(lines)

"""Present 金标：scenario 命中 + 版式静态检查（不打模型）。

用例覆盖：价格偏弱、机会为 0、点名单股/贡献、扫描命中、止盈止损对照。
检查：metrics 块、结论引用、无黑话、无荐股、下一步 ≤2。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple, TypedDict

from core.modules.agent.core.code.infra.present.present import resolve_present_scenario
from core.modules.agent.core.code.infra.present.present_metrics import (
    PRESENT_METRICS,
    scenario_layout,
)


class PresentCase(TypedDict):
    text: str
    tools: List[Dict[str, Any]]
    scenario: str
    note: str


PRESENT_RESOLVE_CASES: List[PresentCase] = [
    {
        "text": "这段价格回测怎么样",
        "tools": [{"tool": "read_report", "ok": True, "kind": "execution", "layer": "price"}],
        "scenario": "backtest_price",
        "note": "价格偏弱解读入口",
    },
    {
        "text": "机会数为 0 怎么回事",
        "tools": [{"tool": "read_report", "ok": True, "kind": "execution", "layer": "enum"}],
        "scenario": "backtest_enum",
        "note": "机会盘点为空",
    },
    {
        "text": "哪些股贡献大",
        "tools": [{"tool": "list_strategy_entities", "ok": True}],
        "scenario": "backtest_price",
        "note": "贡献并进价格模版",
    },
    {
        "text": "这只股票这次回测怎么样",
        "tools": [{"tool": "read_report", "ok": True, "kind": "entity"}],
        "scenario": "backtest_price",
        "note": "点名单股",
    },
    {
        "text": "扫描结果怎么样",
        "tools": [{"tool": "read_report", "ok": True, "kind": "scan"}],
        "scenario": "backtest_scan",
        "note": "扫描命中",
    },
    {
        "text": "止盈止损对照解读一下",
        "tools": [{"tool": "read_report", "ok": True, "kind": "attribution"}],
        "scenario": "backtest_attribution",
        "note": "参数对照",
    },
]


# 手工对照用的「合格呈现」样例（静态检查，不经 LLM）
PRESENT_FORMAT_FIXTURES: Dict[str, str] = {
    "backtest_price": """## 价格回测

#### 一句话总览

> 结论：这段回测偏弱，赚得不多。

#### 关键结果

```metrics
年化收益 | -5.2% | 这段没跑赢
胜率 | 42% | 不到一半交易赚钱
平均持仓 | 3 天 | 偏超短
交易笔数 | 120
```

#### 推论

1. **确定能说的**：整体偏弱。
2. **可能的原因**：可能区间行情不匹配。

新茶提供的仅仅是参考建议，无法为您的结果负责哦。

[下一步]
要不要用 100 万元本金做一版资金模拟？
要不要试不同的止盈和止损，看结果差多少？
""",
    "backtest_enum": """## 机会盘点

> 结论：这段几乎没有机会，策略几乎没触发。

```metrics
机会总数 | 0 | 这段一共触发了 0 次
涉及股票 | 0 / 300 | 池子里没有股票被触发
触发比例 | 0%
```

#### 推论

1. **确定能说的**：机会为 0。
2. **可能的原因**：常见是条件过严或区间无行情。

新茶提供的仅仅是参考建议，无法为您的结果负责哦。

[下一步]
要不要放宽一点入场条件再盘点一次？
""",
    "backtest_scan": """## 今日扫描

> 结论：今天机会不多，名单里只有几只。

```metrics
扫描日期 | 20261208
机会总数 | 4 | 这一天触发了 4 次
命中股票 | 3 / 5000
```

名单里有：示例 A、示例 B（扫描命中，不是推荐买入）。

新茶提供的仅仅是参考建议，无法为您的结果负责哦。

[下一步]
要不要看其中一只的历史回测表现？
""",
}


_JARGON_RE = re.compile(
    r"(价格层|资金层|枚举层|\battribution\b|\bsensitivity\b|\benumerate\b)",
    re.I,
)
_ADVICE_RE = re.compile(r"(该买|值得买|建议买入|强烈推荐买入|稳赚)")
_NEXT_BLOCK_RE = re.compile(r"\[下一步\]\s*(.*)", re.S)


@dataclass(frozen=True)
class FormatCheck:
    ok: bool
    fail_reasons: Tuple[str, ...]


def check_present_format(scenario: str, body: str) -> FormatCheck:
    """版式静态闸：metrics / 结论 / 无黑话 / 无荐股 / 下一步 ≤2。"""
    text = str(body or "")
    layout = scenario_layout(scenario)
    fails: List[str] = []
    if layout and layout.get("require_conclusion_quote"):
        if "> 结论" not in text and "结论：" not in text:
            fails.append("missing_conclusion")
    if layout and layout.get("require_metrics"):
        if "```metrics" not in text and "**胜率**" not in text and "**机会总数**" not in text:
            # 至少要有 metrics 块或等价短列表指标
            if not re.search(r"^\s*[-*]\s+\*\*.+\*\*", text, re.M):
                fails.append("missing_metrics")
    if layout:
        h2 = layout.get("h2") or ""
        if h2 and h2 not in text and f"## {h2}" not in text:
            # 允许一级标题变体：文中出现 h2 词即可
            if h2 not in text:
                fails.append(f"missing_h2:{h2}")
    if _JARGON_RE.search(text):
        fails.append("jargon")
    if _ADVICE_RE.search(text):
        fails.append("stock_advice")
    m = _NEXT_BLOCK_RE.search(text)
    if m:
        lines = [
            ln.strip()
            for ln in m.group(1).strip().splitlines()
            if ln.strip() and not ln.strip().startswith("#")
        ]
        # 免责后的下一步问句；过滤空与免责残留
        asks = [ln for ln in lines if not ln.startswith("新茶提供")]
        if len(asks) > 2:
            fails.append(f"too_many_next_steps:{len(asks)}")
    return FormatCheck(ok=not fails, fail_reasons=tuple(fails))


def evaluate_resolve_cases(
    cases: Sequence[PresentCase] | None = None,
) -> List[Tuple[PresentCase, Optional[str], bool]]:
    out: List[Tuple[PresentCase, Optional[str], bool]] = []
    for case in cases or PRESENT_RESOLVE_CASES:
        got = resolve_present_scenario(case["text"], case["tools"])
        out.append((case, got, got == case["scenario"]))
    return out


def evaluate_format_fixtures(
    fixtures: Mapping[str, str] | None = None,
) -> List[Tuple[str, FormatCheck]]:
    data = fixtures or PRESENT_FORMAT_FIXTURES
    return [(key, check_present_format(key, body)) for key, body in data.items()]


def assert_metrics_aligned_with_reports() -> None:
    """highlight/more 键必须落在工具摘要字段内。"""
    from core.modules.agent.core.code.tools.strategy.read_reports import (
        ATTRIBUTION_SUMMARY_FIELDS,
        ENUM_SUMMARY_FIELDS,
        PORTFOLIO_SUMMARY_FIELDS,
        PRICE_SUMMARY_FIELDS,
        SCAN_SUMMARY_FIELDS,
    )

    allowed = {
        "backtest_price": frozenset(PRICE_SUMMARY_FIELDS),
        "backtest_enum": frozenset(ENUM_SUMMARY_FIELDS),
        "backtest_portfolio": frozenset(PORTFOLIO_SUMMARY_FIELDS),
        "backtest_scan": frozenset(SCAN_SUMMARY_FIELDS),
        "backtest_attribution": frozenset(ATTRIBUTION_SUMMARY_FIELDS),
    }
    for scenario, spec in PRESENT_METRICS.items():
        pool = allowed[scenario]
        for row in spec["highlight"] + spec["more"]:
            key = row["key"]
            if key not in pool:
                raise AssertionError(f"{scenario}.{key} not in report summary fields")

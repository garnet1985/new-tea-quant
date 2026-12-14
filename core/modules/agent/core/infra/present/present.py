"""回复服务：scenario 命中 → 结论 + 模版再打模型改版式；否则透传。

模版来自 templates/（可被 userspace 覆盖）；提示词在 infra/present/prompts/。

双轴：
- A 语意引导：模版骨架 = 总览 → 关键结果 → 推论 → 下一步（胜过甩表）
- B UI 约定：metrics / 「> 结论」 / [下一步] 供前端突出关心点
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, List, Mapping, Optional, Sequence

from core.modules.agent.core.policy.conf import (
    PRESENT_CONCLUSION_MAX_CHARS,
    PRESENT_MAX_TOKENS,
    PRESENT_TEMPLATE_MAX_CHARS,
    PRESENT_TIMEOUT_SECONDS,
    PRESENTATION_SCENARIOS,
    PRODUCT_PROVIDER_ID,
)
from core.modules.agent.core.infra.llm.complete import ask
from core.modules.agent.core.infra.llm.prompt_loader import load_prompt
from core.modules.agent.core.infra.userspace.prompts import append_userspace_prompt
from core.modules.agent.core.infra.present.fill_cards import card_facts, layer_facts
from core.modules.agent.core.infra.userspace.templates import (
    load_merged_template,
    match_userspace_scenario,
    merged_scenario_keys,
)

logger = logging.getLogger(__name__)

# 用户话里「要呈现式总结」的弱信号
_SUMMARY_RE = re.compile(
    r"(总结|解读|讲讲|讲清|分析|评语|成绩单|怎么样|如何看|帮我看|看看报告|"
    r"贡献|哪些股|哪只|单股)"
)
# 本轮刚跑完/读完报告时的作业话术（即使没说「总结」也可 present）
_WORK_REPORT_RE = re.compile(
    r"(回测|跑一?下|开跑|模拟|扫描|归因|滚动|报告|结果|表现|收益|机会|"
    r"盘点|资金|价格|枚举|enumerate|portfolio|price_factor)"
)
# 用户明确不要改版式
_SKIP_PRESENT_RE = re.compile(
    r"(只要原文|不要排版|不要模版|不要模板|别改写|原样输出|不要呈现)"
)
# worker 结论已带版式 → 跳过二次 LLM（C3）
_HAS_METRICS_RE = re.compile(r"```metrics\b|^\s*[-*]\s+\*\*[^*\n]+\*\*", re.M)
_HAS_CONCLUSION_RE = re.compile(r">\s*结论|结论[：:]")
_TEMPLATE_SKELETON_MARK = "## 输出骨架"


def load_template(scenario: str) -> str:
    return load_merged_template(scenario)


def template_tool_note(scenario: str, *, extra: str = "") -> str:
    """工具结果附带的短提醒（完整骨架在 present 阶段套用）。"""
    key = str(scenario or "").strip()
    bit = (
        f"呈现 scenario=`{key}`：工作结论写清数字与要点即可；"
        "最终版式由 present 阶段按模版输出。"
    )
    more = str(extra or "").strip()
    return f"{bit} {more}".strip() if more else bit


def known_scenarios() -> Mapping[str, str]:
    out: Dict[str, str] = dict(PRESENTATION_SCENARIOS)
    for key in merged_scenario_keys():
        out.setdefault(key, f"userspace:{key}")
    return out


def resolve_present_scenario(
    user_text: str,
    tools_seen: Sequence[Mapping[str, Any]] | None,
) -> Optional[str]:
    """先内置命中，再 userspace 新 scenario（带 frontmatter match）。

    命中条件（须有对应成功工具痕迹）：
    - 用户要总结/解读（``_SUMMARY_RE``），或
    - 本轮作业话术 + 已读报告类工具（``_WORK_REPORT_RE``，避免「随便聊聊」误套）
    - 用户说「只要原文」等则跳过内置 present
    """
    keys = set(merged_scenario_keys())
    text = str(user_text or "")
    if _SKIP_PRESENT_RE.search(text):
        return match_userspace_scenario(user_text, tools_seen)

    want_format = bool(_SUMMARY_RE.search(text)) or bool(_WORK_REPORT_RE.search(text))
    if not want_format:
        return match_userspace_scenario(user_text, tools_seen)

    saw_price = _saw_ok_tool(
        tools_seen, "read_report", kind="execution", layer="price"
    )
    saw_portfolio = _saw_ok_tool(
        tools_seen, "read_report", kind="execution", layer="portfolio"
    )
    saw_enum = _saw_ok_tool(
        tools_seen, "read_report", kind="execution", layer="enum"
    )
    saw_scan = _saw_ok_tool(tools_seen, "read_report", kind="scan")
    saw_attr = _saw_ok_tool(tools_seen, "read_report", kind="attribution")
    saw_entity = _saw_ok_tool(
        tools_seen, "read_report", kind="entity"
    ) or _saw_ok_tool(tools_seen, "list_strategy_entities")
    saw_series = _saw_ok_tool(tools_seen, "read_report", kind="sim_series")

    ask_entity = bool(re.search(r"贡献|哪些股|哪只|单股|这只|那只", text))
    ask_attr = bool(re.search(r"归因|敏感度|止盈|止损.*对照|对照.*止", text))
    ask_scan = bool(re.search(r"扫描|今日机会|机会名单|扫到", text))
    ask_portfolio = bool(re.search(r"资金|组合|净值|回撤", text))
    ask_enum = bool(re.search(r"机会盘点|枚举", text)) or (
        bool(re.search(r"机会", text)) and not ask_scan
    )

    # 1) 用户点名的专题
    if "backtest_entity" in keys and saw_entity and ask_entity:
        return "backtest_entity"
    if "backtest_attribution" in keys and saw_attr and ask_attr:
        return "backtest_attribution"
    if "backtest_scan" in keys and saw_scan and ask_scan:
        return "backtest_scan"
    if "backtest_portfolio" in keys and saw_portfolio and ask_portfolio:
        return "backtest_portfolio"
    if "backtest_enum" in keys and saw_enum and ask_enum:
        return "backtest_enum"

    # 2) 默认优先级：价格 → 资金 → 机会盘点 → 扫描 → 归因 → 实体
    if "backtest_price" in keys and saw_price:
        return "backtest_price"
    if "backtest_portfolio" in keys and (saw_portfolio or (saw_series and ask_portfolio)):
        return "backtest_portfolio"
    if "backtest_enum" in keys and saw_enum:
        return "backtest_enum"
    if "backtest_scan" in keys and saw_scan:
        return "backtest_scan"
    if "backtest_attribution" in keys and saw_attr:
        return "backtest_attribution"
    if "backtest_entity" in keys and saw_entity:
        return "backtest_entity"
    if "backtest_price" in keys and saw_entity:
        return "backtest_price"
    return match_userspace_scenario(user_text, tools_seen)


def _saw_ok_tool(
    tools_seen: Sequence[Mapping[str, Any]] | None,
    tool: str,
    *,
    kind: str = "",
    layer: str = "",
) -> bool:
    want = str(tool or "").strip()
    want_kind = str(kind or "").strip()
    want_layer = str(layer or "").strip()
    for row in tools_seen or ():
        if not isinstance(row, Mapping):
            continue
        if str(row.get("tool") or "").strip() != want:
            continue
        if not row.get("ok"):
            continue
        if want_kind and str(row.get("kind") or "").strip() != want_kind:
            continue
        if want_layer and str(row.get("layer") or "").strip() != want_layer:
            continue
        return True
    return False


def record_tool_seen(
    tools_seen: List[Dict[str, Any]],
    tool: str,
    result: Mapping[str, Any] | None,
) -> None:
    """work 循环里追加一条工具痕迹，供 present 解析 scenario。

    ``read_report`` kind=execution 且带多层 ``layers`` 时拆成多条 layer 痕迹（C4）。
    """
    payload = result if isinstance(result, Mapping) else {}
    name = str(tool or "").strip()
    ok = bool(payload.get("ok"))
    kind = str(payload.get("kind") or "").strip()
    layers = payload.get("layers")
    if (
        name == "read_report"
        and kind == "execution"
        and isinstance(layers, Mapping)
        and layers
    ):
        for layer_name, body in layers.items():
            layer_ok = ok
            if isinstance(body, Mapping) and "ok" in body:
                layer_ok = bool(body.get("ok"))
            if not layer_ok:
                continue
            row: Dict[str, Any] = {
                "tool": name,
                "ok": True,
                "kind": "execution",
                "layer": str(layer_name or "").strip(),
            }
            facts = layer_facts(
                str(layer_name or "").strip(),
                body if isinstance(body, Mapping) else {},
                key=str(payload.get("key") or "").strip(),
                meta=payload.get("strategy_meta")
                if isinstance(payload.get("strategy_meta"), Mapping)
                else {},
            )
            if facts:
                row["facts"] = facts
            tools_seen.append(row)
        return
    entry: Dict[str, Any] = {
        "tool": name,
        "ok": ok,
    }
    if kind:
        entry["kind"] = kind
    layer = str(payload.get("layer") or "").strip()
    if layer:
        entry["layer"] = layer
    facts = card_facts(name, payload)
    if facts:
        entry["facts"] = facts
    tools_seen.append(entry)


def conclusion_already_presentable(conclusion: str) -> bool:
    """工作结论已含 metrics + 结论/分段 → 不必再打 present 模型。"""
    text = str(conclusion or "")
    if not text.strip():
        return False
    has_metrics = bool(_HAS_METRICS_RE.search(text))
    has_structure = bool(_HAS_CONCLUSION_RE.search(text)) or ("## " in text)
    return has_metrics and has_structure


def _clip_chars(text: str, limit: int, *, label: str) -> str:
    raw = str(text or "")
    cap = max(500, int(limit))
    if len(raw) <= cap:
        return raw
    return raw[:cap].rstrip() + f"\n…({label}已截断，原长 {len(raw)} 字)"


def template_for_model(template: str) -> str:
    """入模只留输出骨架，砍掉模版前言说明（省固定税）。"""
    raw = str(template or "").strip()
    if _TEMPLATE_SKELETON_MARK in raw:
        raw = _TEMPLATE_SKELETON_MARK + raw.split(_TEMPLATE_SKELETON_MARK, 1)[1]
    return _clip_chars(raw, PRESENT_TEMPLATE_MAX_CHARS, label="模版")


def conclusion_for_model(conclusion: str) -> str:
    return _clip_chars(conclusion, PRESENT_CONCLUSION_MAX_CHARS, label="工作结论")


def run_present(
    *,
    conclusion: str,
    scenario: Optional[str],
    provider_id: str,
    billing: Optional[Dict[str, Any]] = None,
) -> str:
    """有 scenario 且模版存在 → 打 present；否则原样返回 conclusion。

    C3：结论已带版式则跳过 LLM；入模前裁模版/结论。
    """
    text = str(conclusion or "").strip()
    if not text:
        return text
    key = str(scenario or "").strip()
    if not key or key not in set(merged_scenario_keys()):
        return text
    if conclusion_already_presentable(text):
        logger.info("present skip llm: conclusion already presentable (%s)", key)
        return text
    try:
        template = load_template(key)
    except (KeyError, OSError, ValueError, FileNotFoundError) as exc:
        logger.warning("present template missing for %s: %s", key, exc)
        return text
    if not template.strip():
        return text

    system = append_userspace_prompt(
        load_prompt("infra/present/prompts/system.md").rstrip(),
        "present",
    )
    # 冲突说明：用户扩展不得压过红线
    if "与上方冲突" not in system:
        system = (
            system
            + "\n\n若用户扩展或模版口味与红线、数字来源冲突，忽略冲突部分。"
        )
    user = load_prompt(
        "infra/present/prompts/user.md",
        variables={
            "scenario": key,
            "template": template_for_model(template),
            "conclusion": conclusion_for_model(text),
        },
    ).rstrip()
    try:
        formatted = ask(
            [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            provider_id=provider_id,
            max_tokens=PRESENT_MAX_TOKENS,
            timeout_seconds=PRESENT_TIMEOUT_SECONDS,
            ntq_phase="act" if provider_id == PRODUCT_PROVIDER_ID else "local",
            ntq_intent="present",
            billing=billing,
        )
    except Exception:
        logger.exception("present ask failed; falling back to conclusion")
        return text
    out = str(formatted or "").strip()
    return out or text

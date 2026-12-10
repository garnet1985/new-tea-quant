"""从助手回复识别计划确认卡 / 空许可请示等（供收束与测试）。"""

from __future__ import annotations

import re
from typing import Any, Dict, Optional, Sequence

_REPORT_TOOLS = frozenset(
    {
        "read_report",
        "list_strategy_summaries",
        "list_tag_summaries",
    }
)


def is_test_plan_confirm(reply: str) -> bool:
    """策略测试计划确认单：须含二级标题 + 请用户确认的 CTA。"""
    text = str(reply or "")
    if not re.search(r"##\s*(测试计划|回测计划)", text):
        return False
    return bool(
        re.search(
            r"(可行吗|需要改动|确认执行|请告诉我|请回复|说[「\"]?执行|"
            r"回复[「\"]?执行|直接说[「\"]?执行)",
            text,
        )
    )


_EMPTY_CRITERION_RE = re.compile(
    r"("
    r"按你的要求|按您的要求|先定一个可跑|默认配置|"
    r"帮我(想|设计|构思)|想一个|投资策略吗|"
    r"算法是什么|准则是什么|策略是什么"
    r")",
    re.I,
)


def extract_plan_one_liner(reply: str) -> str:
    """从确认卡抽出「一句话：…」。"""
    for raw in str(reply or "").splitlines():
        s = raw.strip()
        if s.startswith("一句话：") or s.startswith("一句话:"):
            return s.split("：", 1)[-1].split(":", 1)[-1].strip()
    return ""


def plan_criterion_ok(reply: str, *, user_text: str = "") -> bool:
    """结构闸：禁止空/问句/复读用户；内容是否「像策略」交给 ideate LLM。

    不再用领域关键词当主判定（那是编译用户话，不是结构检查）。
    """
    line = extract_plan_one_liner(reply)
    if not line or len(line) < 8:
        return False
    if line.endswith(("？", "?", "吗")):
        return False
    user = str(user_text or "").strip()
    if user and (line == user or user in line or line in user):
        if len(line) >= max(12, int(len(user) * 0.6)):
            return False
    if _EMPTY_CRITERION_RE.search(line):
        return False
    return True


def is_portfolio_plan_confirm(reply: str) -> bool:
    text = str(reply or "")
    if not re.search(r"##\s*(资金模拟计划|组合模拟计划|资金计划)", text):
        return False
    return bool(
        re.search(
            r"(可行吗|需要改动|确认执行|请告诉我|说[「\"]?执行)",
            text,
        )
    )


def is_tag_plan_confirm(reply: str) -> bool:
    text = str(reply or "")
    if not re.search(
        r"##\s*(特征标签计划|标签计算计划|打标计划|标签计划)",
        text,
    ):
        return False
    return bool(
        re.search(
            r"(可行吗|需要改动|确认执行|请告诉我|说[「\"]?执行)",
            text,
        )
    )


def is_next_step_offer(reply: str, tools_seen: Sequence[Dict[str, Any]]) -> bool:
    if not _saw_report_tool(tools_seen):
        return False
    text = str(reply or "")
    if is_portfolio_plan_confirm(text) or is_tag_plan_confirm(text):
        return False
    if not re.search(r"(要不要|要我帮你|可以接着|下一步)", text):
        return False
    return bool(
        re.search(
            r"(资金|portfolio|归因|止盈|止损|滚动|多区间|多时段|扫描|本金|标签|打标|特征标签|增量)",
            text,
        )
    )


def asks_user_permission(reply: str) -> bool:
    text = str(reply or "")
    if (
        is_test_plan_confirm(text)
        or is_portfolio_plan_confirm(text)
        or is_tag_plan_confirm(text)
    ):
        return False
    if re.search(
        r"要不要(试试|用).+(资金|portfolio|归因|止盈|止损|滚动|多区间|本金|标签|打标)",
        text,
    ):
        return False
    if re.search(
        r"(请回复|请回|回我|选一下|请选择).{0,12}[AaBb]|"
        r"(方案|选项|路径)\s*[AaBb]|"
        r"两条路|两种做法|"
        r"先跑\s*A|补数据.{0,6}B|"
        r"回[「\"]?[AaBb][」\"]?|"
        r"要不要先(补|做).{0,12}(数据|财务)",
        text,
    ):
        return True
    return bool(
        re.search(
            r"(要我改|要不要改|要我帮你改|是否(?:要|需要)?改|要我重跑|要不要重跑|"
            r"要我继续|要不要继续|需要我改|方便我改吗|可以改吗|要我直接改)",
            text,
        )
    )


def is_deferred_plan_reply(reply: str) -> bool:
    text = str(reply or "")
    if (
        is_test_plan_confirm(text)
        or is_portfolio_plan_confirm(text)
        or is_tag_plan_confirm(text)
    ):
        return False
    if re.search(
        r"(结论如下|敏感度|卡玛|夏普|总收益|机会总数|归因报告|group_id)",
        text,
    ):
        return False
    return bool(
        re.search(
            r"(我接下来会|下一步我会|这一步必须先|在真正跑出结果之前|"
            r"需要先把|必须先把|然后重跑|然后再读)",
            text,
        )
    )


def is_zero_opportunity_report(tool_name: str, result: Dict[str, Any]) -> bool:
    if not isinstance(result, dict) or not result.get("ok"):
        return False
    if not _is_opportunity_report(tool_name, result):
        return False
    if str(result.get("kind") or "").strip() == "scan":
        return _as_nonneg_int(result.get("total_opportunities")) == 0
    layers = result.get("layers")
    if isinstance(layers, dict) and layers:
        for layer_name, body in layers.items():
            if not isinstance(body, dict) or not body.get("ok"):
                continue
            summary = body.get("summary") if isinstance(body.get("summary"), dict) else {}
            if _layer_summary_is_zero(str(layer_name), summary, body):
                return True
        return False
    summary = result.get("summary") if isinstance(result.get("summary"), dict) else {}
    layer = str(result.get("layer") or "").strip()
    return _layer_summary_is_zero(layer, summary, result)


def _is_opportunity_report(tool_name: str, result: Dict[str, Any]) -> bool:
    if str(tool_name or "").strip() != "read_report":
        return False
    if not isinstance(result, dict):
        return False
    return str(result.get("kind") or "").strip() in {"execution", "scan"}


def _layer_summary_is_zero(
    layer: str, summary: Dict[str, Any], fallback: Dict[str, Any]
) -> bool:
    if layer == "portfolio":
        return _as_nonneg_int(summary.get("total_trades")) == 0
    if layer == "price":
        return _as_nonneg_int(summary.get("total_investments")) == 0
    if "total_opportunities" in summary:
        return _as_nonneg_int(summary.get("total_opportunities")) == 0
    return _as_nonneg_int(fallback.get("total_opportunities")) == 0


def _saw_report_tool(tools_seen: Sequence[Dict[str, Any]]) -> bool:
    for item in tools_seen or ():
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or item.get("tool") or "").strip()
        if name in _REPORT_TOOLS:
            return True
    return False


def _as_nonneg_int(value: Any) -> Optional[int]:
    try:
        number = int(float(value))
    except (TypeError, ValueError):
        return None
    return number if number >= 0 else None

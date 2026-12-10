"""计划确认单的结构化对象（P1 协议 SSOT）。

worker 的模型输出可携带 ``action`` / ``plan`` 字段：

```json
{"action": "propose_plan", "plan": {"kind": "test", "one_liner": "…", …}, "reply": "<短确认卡>"}
```

harness 据此做 schema 校验并把对象落进 ``task.plan``（revise 按对象改，不再整卡重生成）。
``reply_detect`` 的确认卡正则降级为「模型未给 plan 时的过渡兜底」；新路径一律走本模块。
"""

from __future__ import annotations

import re
from typing import Any, Dict, Optional

PLAN_KINDS = frozenset({"test", "portfolio", "tag"})

# 文本字段 → 截断上限；defaults 为字符串列表（最多 6 条）
_FIELD_MAX: dict[str, int] = {
    "one_liner": 400,
    "pool": 200,
    "entry": 200,
    "exits": 200,
    "key": 120,
    "mode": 120,
}
_TEXT_FIELDS = tuple(_FIELD_MAX)

# 从 reply_detect._EMPTY_CRITERION_RE 上收：空话/复读判定唯一处
_EMPTY_CRITERION_RE = re.compile(
    r"("
    r"按你的要求|按您的要求|先定一个可跑|默认配置|"
    r"帮我(想|设计|构思)|想一个|投资策略吗|"
    r"算法是什么|准则是什么|策略是什么"
    r")",
    re.I,
)


def normalize_plan_obj(raw: Any) -> Dict[str, Any]:
    """任意 dict → 规范 plan 对象（截断/去非法字段）；非 dict 或全空 → {}。"""
    if not isinstance(raw, dict):
        return {}
    out: Dict[str, Any] = {}
    kind = str(raw.get("kind") or "").strip().lower()
    out["kind"] = kind if kind in PLAN_KINDS else "test"
    for field, limit in _FIELD_MAX.items():
        val = str(raw.get(field) or "").strip()
        if val:
            out[field] = val[:limit]
    defaults = raw.get("defaults")
    if isinstance(defaults, list):
        items = [str(x).strip()[:120] for x in defaults if str(x or "").strip()]
        if items:
            out["defaults"] = items[:6]
    return out if set(out) - {"kind"} else {}


def parse_plan_obj(payload: Any) -> Optional[Dict[str, Any]]:
    """从模型决策 JSON 抽 ``plan`` 字段；未携带 → None（区别于「带了但不合格」）。"""
    if not isinstance(payload, dict):
        return None
    if "plan" not in payload:
        return None
    return normalize_plan_obj(payload.get("plan")) or {}


def build_plan(
    *,
    kind: str = "test",
    one_liner: str = "",
    **fields: Any,
) -> Dict[str, Any]:
    """从零散字段（如确认卡正则抽取）组装 plan 对象（过渡兜底用）。"""
    payload: Dict[str, Any] = {"kind": kind, "one_liner": str(one_liner or "")}
    payload.update(fields)
    return normalize_plan_obj(payload)


def plan_one_liner(plan: Any) -> str:
    if not isinstance(plan, dict):
        return ""
    return str(plan.get("one_liner") or "").strip()


def criterion_line_ok(line: str, *, user_text: str = "") -> bool:
    """「一句话」结构闸（唯一实现）：禁空/问句/复读用户/空话套话。"""
    line = str(line or "").strip()
    if len(line) < 8:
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


def plan_obj_ok(plan: Any, *, user_text: str = "") -> bool:
    """结构化 plan 的合格判定：one_liner 过结构闸即可（其余字段可选补齐）。"""
    return criterion_line_ok(plan_one_liner(plan), user_text=user_text)


def plan_projection(plan: Any) -> str:
    """task.plan → 投影文本（供 context / nudge 引用）。"""
    plan = normalize_plan_obj(plan)
    if not plan:
        return ""
    lines = ["计划对象："]
    one = plan_one_liner(plan)
    if one:
        lines.append(f"- 一句话：{one}")
    for label, key in (
        ("主题池", "pool"),
        ("入场", "entry"),
        ("出场", "exits"),
        ("策略 key", "key"),
        ("方式", "mode"),
    ):
        val = str(plan.get(key) or "").strip()
        if val:
            lines.append(f"- {label}：{val}")
    defaults = plan.get("defaults")
    if isinstance(defaults, list) and defaults:
        lines.append("- 默认：" + "；".join(str(x) for x in defaults))
    return "\n".join(lines)


__all__ = [
    "PLAN_KINDS",
    "build_plan",
    "criterion_line_ok",
    "normalize_plan_obj",
    "parse_plan_obj",
    "plan_obj_ok",
    "plan_one_liner",
    "plan_projection",
]
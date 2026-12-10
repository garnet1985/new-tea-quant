"""Chain 工具闸：按 tool_policy 放行后调 catalog；越界记 visited，不崩整轮。"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence

from core.modules.agent.core.infra.loop.step import Step
from core.modules.agent.core.tools.tool_catalog import ToolCatalog
from core.modules.agent.core.tools.tool_runner import run_tool


def _append_visited(short: Dict[str, Any], entry: Mapping[str, Any]) -> None:
    visited = short.get("visited")
    if not isinstance(visited, list):
        visited = []
        short["visited"] = visited
    visited.append(dict(entry))


def catalog_tool_names(catalog: ToolCatalog) -> List[str]:
    return [spec.name for spec in catalog.list_tools()]


def invoke_allowed(
    step: Step,
    catalog: ToolCatalog,
    name: str,
    arguments: Optional[Dict[str, Any]] = None,
    *,
    short: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """按 step.tool_policy 闸门调用工具。

    返回统一信封::
        {"ok": bool, "denied": bool, "name": str, "result": dict|None, "error": str|None}
    若传入 ``short``，每次调用追加 ``visited`` 摘要（含 tool_denied）。
    """
    tool = str(name or "").strip()
    args = dict(arguments or {})
    allowed = step.resolve_allowed_tools(catalog_tool_names(catalog))
    if tool not in allowed:
        out = {
            "ok": False,
            "denied": True,
            "name": tool,
            "result": None,
            "error": f"tool_denied:{tool}",
        }
        if short is not None:
            _append_visited(
                short,
                {
                    "tool": tool,
                    "ok": False,
                    "denied": True,
                    "error": out["error"],
                },
            )
        return out

    try:
        result = run_tool(catalog, tool, args)
    except Exception as exc:  # noqa: BLE001 — chain 不因单次工具失败崩轮
        out = {
            "ok": False,
            "denied": False,
            "name": tool,
            "result": None,
            "error": str(exc) or type(exc).__name__,
        }
        if short is not None:
            _append_visited(
                short,
                {
                    "tool": tool,
                    "ok": False,
                    "denied": False,
                    "error": out["error"],
                },
            )
        return out

    ok = bool(isinstance(result, dict) and result.get("ok", True))
    out = {
        "ok": ok,
        "denied": False,
        "name": tool,
        "result": result if isinstance(result, dict) else {"value": result},
        "error": None
        if ok
        else str((result or {}).get("error") or "tool_failed"),
    }
    if short is not None:
        _append_visited(
            short,
            {
                "tool": tool,
                "ok": ok,
                "denied": False,
                "error": out["error"],
            },
        )
    return out


def invoke_many(
    step: Step,
    catalog: ToolCatalog,
    calls: Sequence[Mapping[str, Any]],
    *,
    short: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """批量 invoke；``calls`` 项为 ``{name, arguments?}``。"""
    outs: List[Dict[str, Any]] = []
    for call in calls:
        name = str(call.get("name") or "").strip()
        raw_args = call.get("arguments")
        args = dict(raw_args) if isinstance(raw_args, dict) else {}
        outs.append(invoke_allowed(step, catalog, name, args, short=short))
    return outs

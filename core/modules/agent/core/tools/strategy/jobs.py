"""start_strategy_job：合并各 start_* 后台任务（传参 job）。"""

from __future__ import annotations

from typing import Any, Dict

from core.modules.agent.core.tools.strategy import background_run as bg

# 规范名 → background_run 函数名（运行时 getattr，便于测试 patch）
_HANDLER_NAMES: Dict[str, str] = {
    "enumerate": "start_enumerate",
    "price_factor": "start_price_factor",
    "portfolio": "start_portfolio",
    "simulate": "start_simulate",
    "attribute_enumerate": "start_attribute_enumerate",
    "attribute_price": "start_attribute_price",
    "attribute_portfolio": "start_attribute_portfolio",
    "rolling": "start_rolling",
    "scan": "start_scan",
}

STRATEGY_JOBS = frozenset(_HANDLER_NAMES)


def start_strategy_job(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """统一启动策略作业。``job`` 见 STRATEGY_JOBS / 别名。"""
    args = dict(arguments or {})
    extra = set(args) - {"key", "job", "kind", "ignore_cache"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}

    raw_job = args.get("job")
    job_key = str(raw_job or "").strip().lower()
    if not job_key:
        return {
            "ok": False,
            "error": (
                "缺少 job。"
                f"可选: {', '.join(sorted(STRATEGY_JOBS))}"
            ),
        }
    if job_key not in _HANDLER_NAMES:
        return {
            "ok": False,
            "error": (
                f"未知 job={job_key!r}。"
                f"可选: {', '.join(sorted(STRATEGY_JOBS))}"
            ),
        }
    from core.infra.project_context import ProjectContext
    from core.infra.project_context.core.base_data import NO_BASE_DATA

    if not ProjectContext.has_base_data():
        return {"ok": False, "error": NO_BASE_DATA, "can_scan_data": False}
    canonical = job_key

    payload: Dict[str, Any] = {"key": args.get("key")}
    if "ignore_cache" in args:
        payload["ignore_cache"] = args.get("ignore_cache")
    # scan 不接受 ignore_cache；handler 内会拒多余参数——先不传
    if canonical == "scan":
        payload = {"key": args.get("key")}
        if args.get("demo") is True:
            payload["demo"] = True

    handler = getattr(bg, _HANDLER_NAMES[canonical])
    out = handler(payload)
    if isinstance(out, dict) and out.get("ok"):
        out = dict(out)
        out.setdefault("job", canonical)
    return out

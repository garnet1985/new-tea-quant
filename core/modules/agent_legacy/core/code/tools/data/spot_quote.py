"""get_spot_quote：A 股准实时报价降级链（结构化源优先）。"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


def get_spot_quote(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """入参 ``symbol``（6 位或 000001.SZ）；返回价/涨跌/来源/时间。禁止当荐股。"""
    args = arguments if isinstance(arguments, dict) else {}
    symbol = str(args.get("symbol") or "").strip()
    if not symbol:
        return {"ok": False, "error": "需要 symbol（A 股 6 位代码，如 600036）"}

    attempts: List[Dict[str, Any]] = []
    quote = _via_akshare_spot(symbol, attempts)
    if quote is None:
        quote = _via_tushare(symbol, attempts)
    if quote is None:
        quote = _via_akshare_last_daily(symbol, attempts)
    if quote is None:
        return {
            "ok": False,
            "error": "结构化报价源均不可用",
            "symbol": symbol,
            "attempts": attempts,
            "next_hint": (
                "可改问新闻背景（web_search），或用 preview_data_rows 核对本机历史 K 线；"
                "不要把网页摘录写成精确现价。"
            ),
        }

    quote["ok"] = True
    quote["as_of"] = datetime.now(timezone.utc).isoformat()
    quote["attempts"] = attempts
    quote["disclaimer"] = "仅供事实核对，不是投资建议；勿据此买卖决策。"
    return quote


def _via_akshare_spot(
    symbol: str, attempts: List[Dict[str, Any]]
) -> Optional[Dict[str, Any]]:
    try:
        from core.modules.data_source.core.service.provider_helper import (
            DataSourceProviderHelper,
        )

        provider = DataSourceProviderHelper.get_provider("akshare")
        raw = provider.get_spot_quote(symbol)
        if not isinstance(raw, dict) or raw.get("price") is None:
            attempts.append({"source": "akshare_spot", "ok": False, "error": "empty"})
            return None
        attempts.append({"source": "akshare_spot", "ok": True})
        return dict(raw)
    except Exception as exc:  # noqa: BLE001 — 降级链需吞掉单源失败
        attempts.append(
            {"source": "akshare_spot", "ok": False, "error": str(exc)[:200]}
        )
        return None


def _via_akshare_last_daily(
    symbol: str, attempts: List[Dict[str, Any]]
) -> Optional[Dict[str, Any]]:
    """盘中失败时的诚实降级：日线收盘，``is_realtime=False``。"""
    try:
        from core.modules.data_source.core.service.provider_helper import (
            DataSourceProviderHelper,
        )

        provider = DataSourceProviderHelper.get_provider("akshare")
        raw = provider.get_last_daily_close(symbol)
        if not isinstance(raw, dict) or raw.get("price") is None:
            attempts.append({"source": "akshare_daily", "ok": False, "error": "empty"})
            return None
        attempts.append({"source": "akshare_daily", "ok": True})
        return dict(raw)
    except Exception as exc:  # noqa: BLE001
        attempts.append(
            {"source": "akshare_daily", "ok": False, "error": str(exc)[:200]}
        )
        return None


def _via_tushare(symbol: str, attempts: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """有 token 且接口可用时再试；失败则记入 attempts。"""
    try:
        from core.modules.data_source.core.service.provider_helper import (
            DataSourceProviderHelper,
        )

        provider = DataSourceProviderHelper.get_provider("tushare")
        getter = getattr(provider, "get_spot_quote", None)
        if not callable(getter):
            attempts.append(
                {"source": "tushare", "ok": False, "error": "no get_spot_quote"}
            )
            return None
        raw = getter(symbol)
        if not isinstance(raw, dict) or raw.get("price") is None:
            attempts.append({"source": "tushare", "ok": False, "error": "empty"})
            return None
        attempts.append({"source": "tushare", "ok": True})
        return dict(raw)
    except Exception as exc:  # noqa: BLE001
        attempts.append({"source": "tushare", "ok": False, "error": str(exc)[:200]})
        return None

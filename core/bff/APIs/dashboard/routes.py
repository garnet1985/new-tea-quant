"""Dashboard routes."""

from flask import request

from core.bff.APIs.dashboard.api_base import dashboard_api_bp
from core.bff.shared.response import error, ok


def _dashboard():
    from core.modules.dashboard import Dashboard

    return Dashboard


def _flag(raw: str) -> bool:
    return str(raw or "").strip().lower() in {"1", "true", "yes", "on"}


@dashboard_api_bp.route("/v1/dashboard/stocks", methods=["GET"])
def get_dashboard_stocks():
    """GET /v1/dashboard/stocks?include_delisted=1"""
    include_delisted = _flag(str(request.args.get("include_delisted") or ""))
    try:
        items = _dashboard().list_stocks(include_delisted=include_delisted)
    except Exception as exc:
        return error(str(exc) or "加载股票列表失败", http_status=500)
    return ok({"items": items, "total": len(items)})


@dashboard_api_bp.route("/v1/dashboard/indicators", methods=["GET"])
def get_dashboard_indicators():
    """GET /v1/dashboard/indicators"""
    catalog = _dashboard().indicator_catalog()
    return ok({"items": catalog, "max_indicators": _dashboard().MAX_INDICATORS})


@dashboard_api_bp.route("/v1/dashboard/stocks/<stock_id>/chart", methods=["GET"])
def get_dashboard_chart(stock_id: str):
    """GET /v1/dashboard/stocks/<stock_id>/chart?term=daily&indicators=ma,macd"""
    term = str(request.args.get("term") or "daily").strip() or "daily"
    raw = str(request.args.get("indicators") or "").strip()
    indicators = [part.strip() for part in raw.split(",") if part.strip()] if raw else []
    try:
        payload = _dashboard().load_chart(stock_id, term=term, indicators=indicators)
    except ValueError as exc:
        return error(str(exc), http_status=400)
    except Exception as exc:
        return error(str(exc) or "加载 K 线失败", http_status=500)
    return ok(payload)


@dashboard_api_bp.route("/v1/dashboard/stocks/<stock_id>/finance", methods=["GET"])
def get_dashboard_finance(stock_id: str):
    """GET /v1/dashboard/stocks/<stock_id>/finance"""
    try:
        payload = _dashboard().load_finance(stock_id)
    except ValueError as exc:
        return error(str(exc), http_status=400)
    except Exception as exc:
        return error(str(exc) or "加载财报失败", http_status=500)
    return ok(payload)

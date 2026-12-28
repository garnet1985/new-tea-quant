"""市场规则目录：只读展示，佣金可写入 userspace。"""

from flask import Blueprint, request

from core.bff.shared.response import error, ok

from core.modules.market_rules.core.catalog import (
    list_market_catalog,
    save_commission_override,
)

market_rules_api_bp = Blueprint("market_rules_api", __name__)


@market_rules_api_bp.route("/v1/market-rules", methods=["GET"])
def get_market_rules():
    return ok({"markets": list_market_catalog()})


@market_rules_api_bp.route("/v1/market-rules/<market_id>/commission", methods=["PUT"])
def put_market_rules_commission(market_id: str):
    body = request.get_json(silent=True) or {}
    try:
        doc = save_commission_override(
            market_id,
            rate=body.get("rate"),
            min_amount=body.get("min_amount", 0),
        )
    except ValueError as exc:
        return error(str(exc), 400)
    return ok({"market": doc})

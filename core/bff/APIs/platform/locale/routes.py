"""GET/PUT /v1/locale — 当前语言与可选项；GET /v1/locale/messages — 已译文案包。"""

from __future__ import annotations

from flask import Blueprint, request

from core.bff.shared.request import json_payload
from core.bff.shared.response import error, ok

from . import service

locale_api_bp = Blueprint("locale_api", __name__)


@locale_api_bp.route("/v1/locale", methods=["GET"])
def get_locale():
    return ok(service.get_locale_payload())


@locale_api_bp.route("/v1/locale/messages", methods=["GET"])
def get_locale_messages():
    prefix = str(request.args.get("prefix") or "").strip()
    return ok(service.get_locale_messages_payload(prefix=prefix))


@locale_api_bp.route("/v1/locale", methods=["PUT"])
def put_locale():
    payload = json_payload()
    if not isinstance(payload, dict):
        return error("请求体须为 JSON 对象", 400, code="bad_request")
    if "lang" not in payload:
        return error("需要 lang 字段", 400, code="lang_required")
    try:
        body = service.set_locale_payload(str(payload.get("lang") or ""))
    except ValueError as exc:
        if str(exc) == "lang_required":
            return error("需要 lang 字段", 400, code="lang_required")
        if str(exc) == "locale_prefs_unavailable":
            return error("无法写入语言偏好", 500, code="locale_prefs_unavailable")
        return error(str(exc), 400, code="bad_request")
    except RuntimeError as exc:
        if str(exc) == "locale_prefs_unavailable":
            return error("无法写入语言偏好", 500, code="locale_prefs_unavailable")
        return error(str(exc), 500, code="locale_error")
    return ok(body)

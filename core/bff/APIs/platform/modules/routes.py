"""GET /v1/modules/catalog · slots · conf"""

from __future__ import annotations

from flask import Blueprint, request

from core.bff.APIs.platform.locale_text import t
from core.bff.shared.request import json_payload
from core.bff.shared.response import error, ok

from . import conf_store, service

modules_api_bp = Blueprint("modules_api", __name__)


@modules_api_bp.route("/v1/modules/catalog", methods=["GET"])
def get_modules_catalog():
    return ok(service.catalog_payload())


@modules_api_bp.route("/v1/modules/<path:module_name>/disable-preview", methods=["GET"])
def get_module_disable_preview(module_name: str):
    try:
        body = service.preview_disable_payload(module_name)
    except ValueError as exc:
        if str(exc) == "module_not_found":
            return error(t("bff.platform.modules.not_found"), 404, code="module_not_found")
        return error(str(exc), 400, code="bad_request")
    return ok(body)


@modules_api_bp.route("/v1/modules/<path:module_name>/enabled", methods=["PUT"])
def put_module_enabled(module_name: str):
    payload = json_payload()
    if not isinstance(payload, dict) or "enabled" not in payload:
        return error(t("bff.platform.modules.enabled_required"), 400, code="bad_request")
    cascade = bool(payload.get("cascade"))
    try:
        body = service.set_enabled_payload(
            module_name, bool(payload.get("enabled")), cascade=cascade
        )
    except ValueError as exc:
        code = str(exc)
        if code == "module_not_found":
            return error(t("bff.platform.modules.not_found"), 404, code="module_not_found")
        if code == "module_not_custom":
            return error(t("bff.platform.modules.not_custom"), 403, code="module_not_custom")
        if code.startswith("cascade_required:"):
            names = code.split(":", 1)[1]
            return error(
                t("bff.platform.modules.cascade_required"),
                409,
                code="cascade_required",
                extra={"cascade": [n for n in names.split(",") if n]},
            )
        if code.startswith("dependencies_unmet:"):
            return error(
                t("bff.platform.modules.dependencies_unmet"),
                400,
                code="dependencies_unmet",
                extra={"detail": code.split(":", 1)[1]},
            )
        return error(str(exc), 400, code="bad_request")
    return ok(body)


@modules_api_bp.route("/v1/modules/slots/<slot_id>", methods=["GET"])
def get_modules_slot(slot_id: str):
    section = request.args.get("section")
    try:
        payload = service.slot_payload(slot_id, section=section)
    except ValueError as exc:
        code = str(exc)
        if code.startswith("unknown_slot"):
            return error(t("bff.platform.modules.unknown_slot"), 404, code="unknown_slot")
        if code == "section_required":
            return error(
                t("bff.platform.modules.section_required"),
                400,
                code="section_required",
            )
        return error(str(exc), 400, code="bad_request")
    return ok(payload)


@modules_api_bp.route("/v1/modules/<path:module_name>/conf", methods=["GET"])
def get_module_conf(module_name: str):
    try:
        values = conf_store.ui_conf_view(module_name)
    except ValueError as exc:
        return _conf_error(exc)
    return ok({"api_version": 1, "module": module_name, "values": values})


@modules_api_bp.route("/v1/modules/<path:module_name>/conf", methods=["PUT"])
def put_module_conf(module_name: str):
    payload = json_payload()
    if not isinstance(payload, dict):
        return error(t("bff.platform.body_must_be_object"), 400, code="bad_request")
    values = payload.get("values")
    try:
        merged = conf_store.put_ui_conf(module_name, values if isinstance(values, dict) else {})
    except ValueError as exc:
        return _conf_error(exc)
    return ok({"api_version": 1, "module": module_name, "values": merged})


def _conf_error(exc: ValueError):
    code = str(exc)
    if code == "module_not_found":
        return error(t("bff.platform.modules.not_found"), 404, code="module_not_found")
    if code == "conf_not_exposed":
        return error(
            t("bff.platform.modules.conf_not_exposed"),
            404,
            code="conf_not_exposed",
        )
    if code == "values_not_object":
        return error(
            t("bff.platform.modules.values_not_object"),
            400,
            code="values_not_object",
        )
    if code.startswith("unknown_keys:"):
        return error(
            t("bff.platform.modules.unknown_keys"),
            400,
            code="unknown_keys",
            extra={"keys": code.split(":", 1)[1]},
        )
    if code.startswith("bad_value:"):
        return error(
            t("bff.platform.modules.bad_value"),
            400,
            code="bad_value",
            extra={"key": code.split(":", 1)[1]},
        )
    if code.startswith("conf_unreadable") or code == "conf_not_mapping":
        return error(t("bff.platform.modules.conf_corrupt"), 400, code="conf_corrupt")
    return error(str(exc), 400, code="bad_request")

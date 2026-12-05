"""Update routes: probe / status / session / start / completion."""

from flask import Blueprint, request

from .service import UpdateService

update_api_bp = Blueprint("update_api", __name__)
_service = UpdateService()


@update_api_bp.route("/v1/update/probe", methods=["GET"])
def probe_update():
    return _service.probe()


@update_api_bp.route("/v1/update/status", methods=["GET"])
def update_status():
    return _service.status()


@update_api_bp.route("/v1/update/session", methods=["POST"])
def save_update_session():
    payload = request.get_json(silent=True) or {}
    return _service.save_session(payload if isinstance(payload, dict) else {})


@update_api_bp.route("/v1/update/start", methods=["POST"])
def start_update():
    payload = request.get_json(silent=True) or {}
    return _service.start(payload if isinstance(payload, dict) else {})


@update_api_bp.route("/v1/update/completion", methods=["POST"])
def consume_update_completion():
    return _service.consume_completion()

"""Setup routes (endpoint definitions)."""

from flask import Blueprint, request

from core.bff.shared.response import ok

from .runtime import SetupRuntimeManager
from .service import SetupService

setup_api_bp = Blueprint("setup_api", __name__)
_setup_service = SetupService(setup_runtime=SetupRuntimeManager())


@setup_api_bp.route('/v1/setup/definition', methods=['GET'])
def get_setup_definition():
    return _setup_service.get_setup_definition()


@setup_api_bp.route('/v1/setup/status', methods=['GET'])
def get_setup_status():
    return _setup_service.get_setup_status()


@setup_api_bp.route('/v1/setup/start', methods=['POST'])
def start_setup():
    return _setup_service.start_setup()


@setup_api_bp.route('/v1/setup/steps/<step_id>/submit', methods=['POST'])
def submit_setup_step(step_id):
    payload = request.get_json(silent=True) or {}
    inputs = payload.get("inputs", {}) if isinstance(payload, dict) else {}
    return _setup_service.submit_setup_step(step_id, inputs)


@setup_api_bp.route('/v1/setup/retry', methods=['POST'])
def retry_setup():
    return _setup_service.retry_setup()


@setup_api_bp.route('/v1/setup/reset', methods=['POST'])
def reset_setup():
    return _setup_service.reset_setup()


@setup_api_bp.route('/v1/setup/steps/db_connection/precheck', methods=['POST'])
def precheck_db_connection():
    payload = request.get_json(silent=True) or {}
    inputs = payload.get("inputs", {}) if isinstance(payload, dict) else {}
    return _setup_service.precheck_db_connection(inputs)


@setup_api_bp.route('/v1/setup/steps/init_userspace/precheck-path', methods=['POST'])
def precheck_userspace_path():
    payload = request.get_json(silent=True) or {}
    inputs = payload.get("inputs", {}) if isinstance(payload, dict) else {}
    return _setup_service.precheck_userspace_path(inputs)


@setup_api_bp.route('/v1/setup/steps/import_data/progress', methods=['GET'])
def get_import_data_progress():
    return _setup_service.get_import_data_progress()


@setup_api_bp.route('/v1/setup/import-data/plan', methods=['GET'])
def get_import_data_plan():
    return _setup_service.get_import_data_plan()


@setup_api_bp.route('/v1/setup/import-data', methods=['POST'])
def import_demo_data():
    return _setup_service.import_demo_data()


@setup_api_bp.route('/v1/setup/ml-extras', methods=['GET'])
def get_ml_extras_status():
    return _setup_service.get_ml_extras_status()


@setup_api_bp.route('/v1/setup/ml-extras', methods=['POST'])
def install_ml_extras():
    return _setup_service.install_ml_extras()


@setup_api_bp.route("/v1/setup/site", methods=["GET"])
def get_site_urls():
    try:
        from userspace.modules.ntq_external.gate import is_enabled as ntq_enabled
        from userspace.modules.ntq_external import site_urls
    except ImportError:
        return ok({})
    if not ntq_enabled():
        return ok({})
    payload = site_urls()
    return ok(payload if isinstance(payload, dict) else {})


def _license_status_with_site_urls() -> dict:
    from core.infra.setup import Setup

    body = dict(Setup.license.status_payload())
    try:
        from userspace.modules.ntq_external.gate import is_enabled as ntq_enabled
        from userspace.modules.ntq_external import site_urls

        if ntq_enabled():
            urls = site_urls()
            if isinstance(urls, dict):
                body["disclaimer_url"] = str(urls.get("disclaimer_url") or "")
                body["license_url"] = str(urls.get("license_url") or "")
    except ImportError:
        pass
    return body


@setup_api_bp.route("/v1/setup/license", methods=["GET"])
def get_license_acceptance():
    return ok(_license_status_with_site_urls())


@setup_api_bp.route("/v1/setup/license/accept", methods=["POST"])
def post_license_acceptance():
    from core.infra.setup import Setup

    newly = not Setup.license.is_accepted()
    Setup.license.accept(source="ui")
    if newly:
        try:
            Setup.trace.app_start(entry="ui")
        except Exception:
            pass
    return ok(_license_status_with_site_urls())


@setup_api_bp.route("/v1/setup/license/decline", methods=["POST"])
def post_license_decline():
    from core.infra.setup import Setup

    Setup.license.exit_process_soon()
    return ok({"exiting": True})

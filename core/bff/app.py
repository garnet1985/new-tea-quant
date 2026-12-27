"""
BFF API 主应用
"""

import atexit

from flask import Flask
from flask_cors import CORS
from .APIs.platform import (
    health_api_bp,
    runtime_api_bp,
    setup_api_bp,
    update_api_bp,
    settings_api_bp,
    ai_api_bp,
    agent_api_bp,
    modules_api_bp,
    locale_api_bp,
)
from .APIs.data import data_contract_api_bp, data_source_api_bp
from .APIs.market_rules import market_rules_api_bp
from .APIs.strategy import strategy_api_bp
from .APIs.tag import tag_api_bp
from .APIs.post_process import post_process_api_bp
from .APIs.series_relation import series_relation_api_bp
from .APIs.dashboard import dashboard_api_bp
from core.bff.conf import conf
from core.bff.constants.http import HTTP_API_MOUNT_PREFIX
from .static_ui import (
    fed_build_ready,
    fed_build_static_dir,
    register_fed_static_routes,
    resolve_fed_build_dir,
    should_mount_fed_build,
)


def create_app():
    build_dir = resolve_fed_build_dir()
    static_folder = None
    static_url_path = None
    if should_mount_fed_build() and fed_build_ready(build_dir):
        static_root = fed_build_static_dir(build_dir).resolve()
        if static_root.is_dir():
            static_folder = str(static_root)
            static_url_path = "/static"

    app = Flask(__name__, static_folder=static_folder, static_url_path=static_url_path)

    CORS(
        app,
        origins=conf["CORS_ALLOW_ORIGINS"],
        methods=conf["CORS_ALLOW_METHODS"],
        allow_headers=conf["CORS_ALLOW_HEADERS"],
        supports_credentials=bool(conf["CORS_ALLOW_CREDENTIALS"]),
        max_age=int(conf["CORS_MAX_AGE"]),
    )

    app.register_blueprint(health_api_bp, url_prefix=HTTP_API_MOUNT_PREFIX)
    app.register_blueprint(setup_api_bp, url_prefix=HTTP_API_MOUNT_PREFIX)
    app.register_blueprint(update_api_bp, url_prefix=HTTP_API_MOUNT_PREFIX)
    app.register_blueprint(strategy_api_bp, url_prefix=HTTP_API_MOUNT_PREFIX)
    app.register_blueprint(settings_api_bp, url_prefix=HTTP_API_MOUNT_PREFIX)
    app.register_blueprint(runtime_api_bp, url_prefix=HTTP_API_MOUNT_PREFIX)
    app.register_blueprint(ai_api_bp, url_prefix=HTTP_API_MOUNT_PREFIX)
    app.register_blueprint(agent_api_bp, url_prefix=HTTP_API_MOUNT_PREFIX)
    app.register_blueprint(modules_api_bp, url_prefix=HTTP_API_MOUNT_PREFIX)
    app.register_blueprint(locale_api_bp, url_prefix=HTTP_API_MOUNT_PREFIX)
    app.register_blueprint(data_contract_api_bp, url_prefix=HTTP_API_MOUNT_PREFIX)
    app.register_blueprint(market_rules_api_bp, url_prefix=HTTP_API_MOUNT_PREFIX)
    app.register_blueprint(data_source_api_bp, url_prefix=HTTP_API_MOUNT_PREFIX)
    app.register_blueprint(tag_api_bp, url_prefix=HTTP_API_MOUNT_PREFIX)
    app.register_blueprint(post_process_api_bp, url_prefix=HTTP_API_MOUNT_PREFIX)
    app.register_blueprint(series_relation_api_bp, url_prefix=HTTP_API_MOUNT_PREFIX)
    app.register_blueprint(dashboard_api_bp, url_prefix=HTTP_API_MOUNT_PREFIX)

    try:
        from .APIs.platform.runtime.job_handlers import register_job_pipeline_handlers

        register_job_pipeline_handlers()
    except Exception:
        import logging

        logging.getLogger(__name__).exception("register_job_pipeline_handlers failed")

    if not register_fed_static_routes(app, build_dir=build_dir):

        @app.route("/", methods=["GET"])
        def index():
            return {
                "message": "BFF API（未挂载 fed/build）",
                "fed_build": str(build_dir),
                "fed_build_ready": fed_build_ready(build_dir),
                "hint": "npm run build（core/ui/fed）或 python launcher.py -d",
                "endpoints": {"health": "/api/health"},
            }

    for _wire_label, _wire_mod in (
        ("app.wirePostProcessManager", "core.modules.post_process.manager_bridge"),
        ("app.wireStrategyManager", "core.modules.strategy.manager_bridge"),
        ("app.wireTagManager", "core.modules.tag.manager_bridge"),
    ):
        try:
            import importlib

            importlib.import_module(_wire_mod).wire_module_manager()
        except Exception as exc:
            from core.bff.shared.client_log import log_degraded

            log_degraded(_wire_label, exc)

    _activate_custom_modules()
    _register_official_trace()
    # WSGI / create_app 与 ``python -m core.bff.app`` 同一套：后台 drain
    _start_trace_drain()
    return app


def _shutdown_worker_children() -> None:
    try:
        from core.infra.utils import Utils

        Utils.process.terminate_multiprocessing_children()
    except Exception as exc:
        from core.bff.shared.client_log import log_degraded

        log_degraded("app.shutdownWorkers", exc)


def _register_shutdown_hooks() -> None:
    atexit.register(_shutdown_worker_children)


def _activate_custom_modules() -> None:
    """启动前装配 custom；单模块失败不阻断应用。"""
    try:
        from core.infra.module_manager import ModuleManager

        ModuleManager.activate_custom()
    except Exception as exc:
        from core.bff.shared.client_log import log_degraded

        log_degraded("app.activateCustom", exc)


def _register_official_trace() -> None:
    """官网模块启动时登记 trace 发送端。"""
    try:
        from core.modules.ntq_external import register_trace_endpoint

        register_trace_endpoint()
    except Exception as exc:
        from core.bff.shared.client_log import log_degraded

        log_degraded("app.registerOfficialTrace", exc)


def _start_trace_drain() -> None:
    """Lazy-start usage trace background drain (must not be a top-level import)."""
    try:
        from core.infra.trace import Trace

        Trace.start_background_drain()
    except Exception as exc:
        from core.bff.shared.client_log import log_degraded

        log_degraded("app.traceDrain", exc)


if __name__ == "__main__":
    import multiprocessing as mp

    mp.freeze_support()
    from core.infra.utils import Utils

    Utils.process.install_interrupt_force_exit()
    _register_shutdown_hooks()
    app = create_app()
    app.run(
        host=str(conf["HOST"]),
        port=int(conf["PORT"]),
        debug=bool(conf["DEBUG"]),
        threaded=bool(conf.get("THREADED", False)),
    )

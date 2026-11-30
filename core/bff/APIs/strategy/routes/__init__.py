"""Register strategy route modules onto ``strategy_api_bp``."""

from .attribution import routes as attribution_routes
from .catalog import routes as catalog_routes
from .decision import routes as decision_routes
from .folder import routes as folder_routes
from .package import routes as package_routes
from .report import routes as report_routes
from .rolling import routes as rolling_routes
from .runner import routes as runner_routes
from .settings import routes as settings_routes
from .version import routes as version_routes

__all__ = [
    "attribution_routes",
    "catalog_routes",
    "decision_routes",
    "folder_routes",
    "package_routes",
    "report_routes",
    "rolling_routes",
    "runner_routes",
    "settings_routes",
    "version_routes",
]

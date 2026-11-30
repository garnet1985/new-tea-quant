"""Register tag route modules onto ``tag_api_bp``."""

from .catalog import routes as catalog_routes
from .runner import routes as runner_routes
from .visualization import routes as visualization_routes

__all__ = [
    "catalog_routes",
    "runner_routes",
    "visualization_routes",
]

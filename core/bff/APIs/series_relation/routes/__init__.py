"""Register series_relation route modules（先注册更具体的 /run /results）。"""

from . import runner_routes as runner_routes
from . import catalog_routes as catalog_routes

__all__ = ["runner_routes", "catalog_routes"]

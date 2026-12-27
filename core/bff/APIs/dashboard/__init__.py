"""Dashboard console API."""

from .api_base import dashboard_api_bp
from . import routes as routes  # register handlers

__all__ = ["dashboard_api_bp", "routes"]

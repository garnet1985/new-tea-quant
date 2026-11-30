"""Post-process console API package."""

from .api_base import post_process_api_bp
from . import routes as routes  # register handlers

__all__ = ["post_process_api_bp", "routes"]

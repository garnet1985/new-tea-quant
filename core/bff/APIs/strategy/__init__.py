"""Strategy domain BFF — HTTP via ``routes/`` (catalog / decision / package / report / settings / version / runner)."""

from .api_base import strategy_api_bp
from . import routes as routes  # register handlers

__all__ = ["strategy_api_bp", "routes"]

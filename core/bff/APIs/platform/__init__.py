"""Platform domain: health, runtime, setup, update, app_settings, ai, agent, modules."""

from .health import health_api_bp
from .runtime import runtime_api_bp
from .setup import setup_api_bp, SetupService, SetupRuntimeManager
from .update import update_api_bp
from .app_settings import settings_api_bp
from .ai import ai_api_bp
from .agent import agent_api_bp
from .modules import modules_api_bp
from .locale import locale_api_bp

__all__ = [
    "health_api_bp",
    "runtime_api_bp",
    "setup_api_bp",
    "SetupService",
    "SetupRuntimeManager",
    "update_api_bp",
    "settings_api_bp",
    "ai_api_bp",
    "agent_api_bp",
    "modules_api_bp",
    "locale_api_bp",
]

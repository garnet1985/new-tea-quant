"""Application update (probe / status / trigger) — thin BFF over Updater.ux."""

from .routes import update_api_bp

__all__ = ["update_api_bp"]

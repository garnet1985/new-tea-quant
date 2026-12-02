"""Update service — delegates to ``Updater.ux``."""

from __future__ import annotations

from typing import Any, Dict, Optional

from core.bff.shared.response import error, ok
from core.infra.updater import Updater


class UpdateService:
    def probe(self):
        result = Updater.ux.probe()
        if not result.get("ok", True) and not result.get("update_available"):
            # 安静失败：仍 200，由 FED Header 决定不提示
            return ok(result)
        return ok(result)

    def status(self):
        return ok(Updater.ux.status())

    def save_session(self, payload: Optional[Dict[str, Any]]):
        body = payload if isinstance(payload, dict) else {}
        saved = Updater.ux.save_session(
            route=str(body.get("route") or ""),
            strategy_key=str(body.get("strategy_key") or ""),
            target_version=str(body.get("target_version") or ""),
            extra={
                k: v
                for k, v in body.items()
                if k not in ("route", "strategy_key", "target_version")
            },
        )
        return ok(saved)

    def start(self, payload: Optional[Dict[str, Any]]):
        body = payload if isinstance(payload, dict) else {}
        session = body.get("session") if isinstance(body.get("session"), dict) else body
        result = Updater.ux.start(session=session if isinstance(session, dict) else None)
        if not result.get("started"):
            return error(str(result.get("detail") or "无法启动升级"), 500, code="upgrade_start_failed")
        return ok(result)

    def consume_completion(self):
        consumed = Updater.ux.consume_completion()
        return ok({"session": consumed, "has_message": consumed is not None})

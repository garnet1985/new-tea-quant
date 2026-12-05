"""Meta settings (``settings.meta``)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict

from core.infra.locale import (
    resolve_localized,
)

from .settings_base import SettingsBase
from .validation_report import ValidationReport


@dataclass
class MetaSettings(SettingsBase):
    """``settings.meta``（展示 / CLI alias；不含 core / is_enabled）。"""

    raw_settings: Dict[str, Any]

    @property
    def meta(self) -> Dict[str, Any]:
        return SettingsBase.ensure_dict_block(self.raw_settings, "meta")

    @property
    def key(self) -> str:
        return str(self.meta.get("key") or "").strip()

    @property
    def display_name(self) -> str:
        return str(resolve_localized(self.meta.get("display_name") or "")).strip()

    @property
    def description(self) -> str:
        desc = self.meta.get("description")
        if desc is None:
            return ""
        resolved = resolve_localized(desc)
        if isinstance(resolved, str):
            return resolved.strip()
        if isinstance(resolved, list):
            parts = [
                str(item).strip() for item in resolved if item and str(item).strip()
            ]
            return "".join(parts)
        return str(resolved).strip()

    @property
    def category(self) -> str:
        """UI 归类标签（选填；空则 FED 归入「未知归类」）。"""
        return str(resolve_localized(self.meta.get("category") or "")).strip()

    @property
    def keywords(self) -> list:
        raw = self.meta.get("keywords")
        if not isinstance(raw, list):
            return []
        out = []
        for item in raw:
            if item is None:
                continue
            text = str(resolve_localized(item)).strip()
            if text:
                out.append(text)
        return out

    def apply_defaults(self) -> None:
        if "meta" not in self.raw_settings or not isinstance(self.raw_settings["meta"], dict):
            self.raw_settings["meta"] = {}
        if "display_name" not in self.meta:
            self.raw_settings["meta"]["display_name"] = ""

    def validate(self) -> ValidationReport:
        report = SettingsBase.new_validation()
        self.apply_defaults()
        if not isinstance(self.raw_settings.get("meta"), dict):
            SettingsBase.add_critical(
                report,
                "meta",
                "meta must be dict",
                suggested_fix='Set meta to {"key": "...", "display_name": "..."}',
            )
        return report

    def to_dict(self) -> Dict[str, Any]:
        self.apply_defaults()
        return dict(self.meta)


__all__ = ["MetaSettings"]

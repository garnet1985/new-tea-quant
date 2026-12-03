"""跨模块：模块清单记录类型。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional


@dataclass(frozen=True)
class ModuleRecord:
    name: str
    package: str
    group: str
    version: str
    min_core_version: str
    description: str
    display_title: Optional[str]
    root: Path
    enabled: bool
    can_disable: bool
    health: str = "ok"
    health_detail: Optional[str] = None
    hooks_declared: bool = False
    has_conf: bool = False
    error: Optional[str] = None

    def to_catalog_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "package": self.package,
            "group": self.group,
            "version": self.version,
            "min_core_version": self.min_core_version,
            "display_title": self.display_title,
            "description": self.description,
            "enabled": self.enabled,
            "can_disable": self.can_disable,
            "health": self.health,
            "health_detail": self.health_detail,
            "hooks_declared": self.hooks_declared,
            "has_conf": self.has_conf,
        }


__all__ = ["ModuleRecord"]

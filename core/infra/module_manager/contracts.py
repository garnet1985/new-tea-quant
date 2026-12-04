"""跨模块：模块清单与依赖记录类型。"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class DependencySpec:
    """module_info.dependencies 的一条边。"""

    name: str
    min_version: Optional[str] = None  # custom→custom 必填；→core/system 为 None

    def to_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {"name": self.name}
        if self.min_version:
            out["min_version"] = self.min_version
        return out


@dataclass(frozen=True)
class UnmetDependency:
    """启用前检查未满足的一条依赖（或本模块 min_core_version）。"""

    name: str
    reason: str  # missing | disabled | unhealthy | version_too_low | core_too_old | forbidden_edge
    detail: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {"name": self.name, "reason": self.reason}
        if self.detail:
            out["detail"] = self.detail
        return out


@dataclass(frozen=True)
class DisablePreview:
    """关闭预览：将连带关闭的下游（逆序）+ 本模块。"""

    module: str
    will_disable: List[str]  # 逆拓扑：下游先、本模块最后
    cascade: List[str]  # will_disable 去掉本模块

    def to_dict(self) -> Dict[str, Any]:
        return {
            "module": self.module,
            "will_disable": list(self.will_disable),
            "cascade": list(self.cascade),
            "requires_confirm": bool(self.cascade),
        }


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
    dependencies: List[DependencySpec] = field(default_factory=list)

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
            "dependencies": [d.to_dict() for d in self.dependencies],
        }


__all__ = ["DependencySpec", "UnmetDependency", "DisablePreview", "ModuleRecord"]

"""扫描 core/ 与 userspace/modules/ 下的 module_info.yaml。"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

import yaml

from core.infra.module_manager.constants import ENABLED_STATE_FILENAME
from core.infra.module_manager.contracts import ModuleRecord
from core.infra.module_manager.core.deps import index_by_name, parse_dependencies
from core.infra.project_context import ProjectContext

_PACKAGE_ENUM = frozenset({"core", "system", "custom"})


def enabled_state_path() -> Path:
    return ProjectContext.path.get_user_config_root() / ENABLED_STATE_FILENAME


def load_enabled_map() -> Dict[str, bool]:
    path = enabled_state_path()
    if not path.is_file():
        return {}
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    if not isinstance(data, dict):
        return {}
    out: Dict[str, bool] = {}
    for key, value in data.items():
        name = str(key or "").strip()
        if name:
            out[name] = bool(value)
    return out


def save_enabled_map(mapping: Dict[str, bool]) -> None:
    path = enabled_state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        yaml.safe_dump(mapping, allow_unicode=True, sort_keys=True),
        encoding="utf-8",
    )


def expected_package(source: str, root: Path) -> str:
    """由物理位置推导 package；声明必须与此一致。"""
    if source == "custom":
        return "custom"
    project = Path(ProjectContext.path.get_project_root()).resolve()
    try:
        rel = root.resolve().relative_to(project / "core")
    except ValueError:
        return "system"
    parts = rel.parts
    if parts and parts[0] == "modules":
        return "core"
    return "system"


def _iter_info_files() -> Iterator[Tuple[str, Path]]:
    """yield (source, module_info_path). source: core | custom"""
    project = Path(ProjectContext.path.get_project_root())
    core_root = project / "core"
    if core_root.is_dir():
        for path in sorted(core_root.rglob("module_info.yaml")):
            yield "core", path
    custom_root = ProjectContext.path.get_userspace_root() / "modules"
    if custom_root.is_dir():
        for path in sorted(custom_root.rglob("module_info.yaml")):
            yield "custom", path


def _parse_info(path: Path) -> Optional[Dict[str, Any]]:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def scan_modules(*, enabled_map: Optional[Dict[str, bool]] = None) -> List[ModuleRecord]:
    enabled_map = enabled_map if enabled_map is not None else load_enabled_map()
    by_name: Dict[str, ModuleRecord] = {}
    for source, path in _iter_info_files():
        data = _parse_info(path)
        root = path.parent
        if data is None:
            # 坏包隔离：占位记录
            bad_name = f"_invalid:{root.as_posix()}"
            by_name[bad_name] = ModuleRecord(
                name=bad_name,
                package="custom" if source == "custom" else "system",
                group="custom" if source == "custom" else "system",
                version="",
                min_core_version="",
                description="",
                display_title=None,
                root=root,
                enabled=False,
                can_disable=False,
                health="error",
                health_detail="module_info_unreadable",
                error="module_info_unreadable",
            )
            continue
        name = str(data.get("name") or "").strip()
        if not name:
            continue
        declared = str(data.get("package") or "").strip()
        expected = expected_package(source, root)
        mismatch = declared != expected or declared not in _PACKAGE_ENUM
        package = declared if declared in _PACKAGE_ENUM else expected
        if mismatch:
            detail = (
                f"package_location_mismatch:declared={declared or '(empty)'},"
                f"expected={expected}"
            )
            deps = parse_dependencies(data.get("dependencies"))
            record = ModuleRecord(
                name=name,
                package=package,
                group=str(data.get("group") or package),
                version=str(data.get("version") or ""),
                min_core_version=str(data.get("min_core_version") or ""),
                description=str(data.get("description") or ""),
                display_title=data.get("display_title") or None,
                root=root,
                enabled=False,
                can_disable=False,
                health="error",
                health_detail=detail,
                error=detail,
                hooks_declared=bool(data.get("hooks")),
                has_conf=(root / "conf" / "defaults.yaml").is_file(),
                dependencies=deps,
            )
            by_name[name] = record
            continue
        can_disable = package == "custom"
        if can_disable:
            enabled = bool(enabled_map.get(name, True))
        else:
            enabled = True
        deps = parse_dependencies(data.get("dependencies"))
        record = ModuleRecord(
            name=name,
            package=package,
            group=str(data.get("group") or package),
            version=str(data.get("version") or ""),
            min_core_version=str(data.get("min_core_version") or ""),
            description=str(data.get("description") or ""),
            display_title=data.get("display_title") or None,
            root=root,
            enabled=enabled,
            can_disable=can_disable,
            health="ok",
            hooks_declared=bool(data.get("hooks")),
            has_conf=(root / "conf" / "defaults.yaml").is_file(),
            dependencies=deps,
        )
        # core 与 custom 撞名：保留先扫到的 core，custom 标 error
        existing = by_name.get(name)
        if existing is not None and existing.package != "custom" and package == "custom":
            by_name[name] = ModuleRecord(
                name=name,
                package="custom",
                group=record.group,
                version=record.version,
                min_core_version=record.min_core_version,
                description=record.description,
                display_title=record.display_title,
                root=root,
                enabled=False,
                can_disable=True,
                health="error",
                health_detail="name_collision_with_core",
                error="name_collision_with_core",
                dependencies=deps,
            )
            continue
        by_name[name] = record

    # 禁止 core|system → custom：声明方标 warning（不阻断扫描）
    indexed = index_by_name(list(by_name.values()))
    for name, rec in list(by_name.items()):
        if rec.package not in {"core", "system"} or rec.health != "ok":
            continue
        bad = [
            d.name
            for d in rec.dependencies
            if (indexed.get(d.name) is not None and indexed[d.name].package == "custom")
        ]
        if not bad:
            continue
        by_name[name] = ModuleRecord(
            name=rec.name,
            package=rec.package,
            group=rec.group,
            version=rec.version,
            min_core_version=rec.min_core_version,
            description=rec.description,
            display_title=rec.display_title,
            root=rec.root,
            enabled=rec.enabled,
            can_disable=rec.can_disable,
            health="warning",
            health_detail=f"forbidden_dep_on_custom:{','.join(bad)}",
            hooks_declared=rec.hooks_declared,
            has_conf=rec.has_conf,
            error=rec.error,
            dependencies=rec.dependencies,
        )

    return sorted(by_name.values(), key=lambda r: (r.package, r.name))


def find_module_dir(module_name: str) -> Optional[Path]:
    name = str(module_name or "").strip()
    if not name:
        return None
    for record in scan_modules():
        if record.name == name and record.health == "ok":
            return record.root
    return None

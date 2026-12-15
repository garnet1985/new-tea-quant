"""扫描 core/ 与 userspace/modules/ 下的 module_info.yaml。"""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

import yaml

from core.infra.module_manager.constants import ENABLED_STATE_FILENAME
from core.infra.module_manager.contracts import ModuleRecord
from core.infra.module_manager.core.deps import index_by_name, parse_dependencies
from core.infra.project_context import ProjectContext

_PACKAGE_ENUM = frozenset({"core", "custom"})
logger = logging.getLogger(__name__)

# 短 TTL：同进程内重复 catalog / list_active 免反复读盘；写 enabled 立即失效。
_SCAN_CACHE_TTL_SEC = 2.0
_scan_cache: Optional[Tuple[float, Tuple[Any, ...], List[ModuleRecord]]] = None


def enabled_state_path() -> Path:
    return ProjectContext.path.get_user_config_root() / ENABLED_STATE_FILENAME


def clear_scan_cache() -> None:
    """测试 / 写路径失效扫描缓存。"""
    global _scan_cache
    _scan_cache = None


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
    """原子写：同目录 tempfile + ``os.replace``，避免并发截断损坏。"""
    import os
    import tempfile

    path = enabled_state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = yaml.safe_dump(mapping, allow_unicode=True, sort_keys=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=".module_enabled_",
        suffix=".tmp",
        dir=str(path.parent),
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    finally:
        clear_scan_cache()


def expected_package(source: str, root: Path) -> str:
    """由物理位置推导 package；声明必须与此一致。

    ``package`` 只表达开关权：``core`` 不可关，``custom`` 可关。
    UI 分区用 ``group``（自由标签），不再用第二套 package 名。
    """
    if source == "custom":
        return "custom"
    return "core"


def _iter_core_info_files(project: Path) -> Iterator[Path]:
    """只扫正式模块根（与 ``publish_prep.module_versions`` 一致）。

    禁止 ``core/**`` 全树 rglob：``init_userspace/assets/userspace`` 等打包树
    会把 custom 的 ``module_info`` 误当成 core 路径。
    """
    for root in (
        project / "core" / "modules",
        project / "core" / "infra",
    ):
        if not root.is_dir():
            continue
        for child in sorted(root.iterdir()):
            if not child.is_dir() or child.name.startswith((".", "__")):
                continue
            info = child / "module_info.yaml"
            if info.is_file():
                yield info
    for single in (
        project / "core" / "ui" / "module_info.yaml",
        project / "core" / "bff" / "module_info.yaml",
        project / "core" / "tables" / "module_info.yaml",
    ):
        if single.is_file():
            yield single


def _iter_info_files() -> Iterator[Tuple[str, Path]]:
    """yield (source, module_info_path). source: core | custom"""
    project = Path(ProjectContext.path.get_project_root())
    for path in _iter_core_info_files(project):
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


def _scan_cache_key(enabled_map: Dict[str, bool]) -> Tuple[Any, ...]:
    return (
        str(Path(ProjectContext.path.get_project_root()).resolve()),
        str(Path(ProjectContext.path.get_userspace_root()).resolve()),
        frozenset(enabled_map.items()),
    )


def scan_modules(*, enabled_map: Optional[Dict[str, bool]] = None) -> List[ModuleRecord]:
    """扫描模块清单。

    默认结果带短 TTL 缓存；传入显式 ``enabled_map`` 时不读写缓存（便于单测）。
    """
    global _scan_cache

    use_cache = enabled_map is None
    mapping = enabled_map if enabled_map is not None else load_enabled_map()
    if use_cache and _scan_cache is not None:
        cached_at, cached_key, cached_rows = _scan_cache
        if (
            time.monotonic() - cached_at < _SCAN_CACHE_TTL_SEC
            and cached_key == _scan_cache_key(mapping)
        ):
            return list(cached_rows)

    rows = _scan_modules_uncached(mapping)
    if use_cache:
        _scan_cache = (time.monotonic(), _scan_cache_key(mapping), list(rows))
    return list(rows)


def _scan_modules_uncached(enabled_map: Dict[str, bool]) -> List[ModuleRecord]:
    by_name: Dict[str, ModuleRecord] = {}
    collisions: List[ModuleRecord] = []
    for source, path in _iter_info_files():
        data = _parse_info(path)
        root = path.parent
        if data is None:
            # 坏包隔离：占位记录
            bad_name = f"_invalid:{root.as_posix()}"
            by_name[bad_name] = ModuleRecord(
                name=bad_name,
                package="custom" if source == "custom" else "core",
                group="custom" if source == "custom" else "core",
                version="",
                min_compatible_core="",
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
                min_compatible_core=str(data.get("min_compatible_core") or ""),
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
            min_compatible_core=str(data.get("min_compatible_core") or ""),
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
        # 撞名：保留 health=ok 的一方；败者同名留在清单里但 health=error，并打日志（不中断）
        existing = by_name.get(name)
        if existing is not None:
            if existing.package != "custom" and package == "custom":
                detail = "name_collision_with_core"
            elif existing.package == "custom" and package == "custom":
                detail = "name_collision_with_custom"
            else:
                detail = "name_collision"
            # 已有坏记录时，后来的健康模块可顶替
            if existing.health != "ok" and record.health == "ok":
                kept, ignored_rec = record, existing
                by_name[name] = record
            else:
                kept, ignored_rec = existing, record
            health_detail = (
                f"{detail}:name={name};kept={kept.root.as_posix()};"
                f"ignored={ignored_rec.root.as_posix()}"
            )
            logger.warning(
                "module name collision: name=%r kept=%s ignored=%s (%s). "
                "Rename the ignored module_info.name — scan continues.",
                name,
                kept.root,
                ignored_rec.root,
                detail,
            )
            collisions.append(
                ModuleRecord(
                    name=name,
                    package=ignored_rec.package,
                    group=ignored_rec.group,
                    version=ignored_rec.version,
                    min_compatible_core=ignored_rec.min_compatible_core,
                    description=ignored_rec.description,
                    display_title=ignored_rec.display_title,
                    root=ignored_rec.root,
                    enabled=False,
                    can_disable=False,
                    health="error",
                    health_detail=health_detail,
                    error=detail,
                    dependencies=ignored_rec.dependencies,
                )
            )
            continue
        by_name[name] = record

    # 禁止 core → custom：声明方标 warning（不阻断扫描）
    indexed = index_by_name(list(by_name.values()) + collisions)
    for name, rec in list(by_name.items()):
        if rec.package != "core" or rec.health != "ok":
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
            min_compatible_core=rec.min_compatible_core,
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

    winners = sorted(by_name.values(), key=lambda r: (r.package, r.name))
    # 撞名败者接在后：get / index 仍优先 health=ok
    return winners + collisions


def find_module_dir(module_name: str) -> Optional[Path]:
    name = str(module_name or "").strip()
    if not name:
        return None
    for record in scan_modules():
        if record.name == name and record.health == "ok":
            return record.root
    return None

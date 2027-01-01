"""extension 与启用 custom 模块的内容根聚合。

只扫描 ``userspace/extension/<kind>/`` 与已启用模块的 ``core/<kind>/``。
"""

from __future__ import annotations

from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence

from core.infra.module_manager.contracts import ContentRoot, ModuleRecord
from core.infra.module_manager.constants import (
    CONTENT_KIND_DATA_CONTRACT,
    CONTENT_KIND_DATA_SOURCE,
    CONTENT_KIND_POST_PROCESS_ADAPTERS,
    CONTENT_KIND_POST_PROCESS_PROCESSORS,
    CONTENT_KIND_SERIES_RELATION,
    CONTENT_KIND_TABLES,
    CONTENT_KIND_TAGS,
    CONTENT_KINDS,
)
from core.infra.project_context import ProjectContext

# kind → extension 下的目录名；模块内放在 core/ 下同名目录
_KIND_REL: Dict[str, Path] = {
    CONTENT_KIND_TABLES: Path("tables"),
    CONTENT_KIND_DATA_CONTRACT: Path("data_contract"),
    CONTENT_KIND_DATA_SOURCE: Path("data_source"),
    CONTENT_KIND_POST_PROCESS_ADAPTERS: Path("adapters"),
    CONTENT_KIND_POST_PROCESS_PROCESSORS: Path("post_processors"),
    CONTENT_KIND_SERIES_RELATION: Path("series_relation"),
    CONTENT_KIND_TAGS: Path("tags"),
}


def _active_custom_code_modules(
    records: Sequence[ModuleRecord],
) -> List[ModuleRecord]:
    out: List[ModuleRecord] = []
    for rec in records:
        if rec.package != "custom" or rec.typed_kind:
            continue
        if not rec.enabled or rec.health != "ok":
            continue
        out.append(rec)
    return out


def list_content_roots(
    kind: str,
    *,
    active_records: Sequence[ModuleRecord],
    require_exists: bool = True,
) -> List[ContentRoot]:
    """先返回 extension 根，再按装配序返回启用 custom 模块的 ``core/`` 内容根。

    ``data_source`` 最后才纳入官网续传根。同名 key 先出现的胜出，所以
    ``userspace/extension`` 和 custom 模块可以盖过官网续传。
    """
    key = str(kind or "").strip()
    if key not in CONTENT_KINDS:
        raise ValueError(f"unknown_content_kind:{key}")
    rel = _KIND_REL[key]
    roots: List[ContentRoot] = []
    seen: set[Path] = set()

    extension_root = (ProjectContext.path.get_extension_root() / rel).resolve()
    if not require_exists or extension_root.is_dir():
        seen.add(extension_root)
        roots.append(
            ContentRoot(
                kind=key,
                path=extension_root,
                module="",
                source="extension",
            )
        )

    for rec in _active_custom_code_modules(active_records):
        candidate = (rec.root / "core" / rel).resolve()
        if require_exists and not candidate.is_dir():
            continue
        if candidate in seen:
            continue
        seen.add(candidate)
        roots.append(
            ContentRoot(
                kind=key,
                path=candidate,
                module=rec.name,
                source="custom_module",
            )
        )

    if key == CONTENT_KIND_DATA_SOURCE:
        official = ProjectContext.path.get_data_source_root().resolve()
        if official not in seen and (not require_exists or official.is_dir()):
            roots.append(
                ContentRoot(
                    kind=key,
                    path=official,
                    module="modules.ntq_external",
                    source="core",
                )
            )
    return roots


def list_content_root_paths(
    kind: str,
    *,
    active_records: Sequence[ModuleRecord],
) -> List[Path]:
    return [
        r.path
        for r in list_content_roots(
            kind,
            active_records=active_records,
            require_exists=True,
        )
    ]


def resolve_named_dir(
    kind: str,
    name: str,
    *,
    active_records: Sequence[ModuleRecord],
    marker_file: Optional[str] = None,
    is_entry: Optional[Callable[[Path], bool]] = None,
) -> Optional[ContentRoot]:
    """在聚合根中按名找子目录。同名出现在两处则报错。"""
    needle = str(name or "").strip()
    if not needle:
        return None

    def _ok(entry: Path) -> bool:
        if is_entry is not None:
            return is_entry(entry)
        if marker_file:
            return entry.is_dir() and (entry / marker_file).is_file()
        return entry.is_dir()

    found: List[ContentRoot] = []
    for root in list_content_roots(
        kind,
        active_records=active_records,
        require_exists=True,
    ):
        entry = root.path / needle
        if _ok(entry):
            found.append(
                ContentRoot(
                    kind=kind,
                    path=entry,
                    module=root.module,
                    source=root.source,
                )
            )
    if len(found) > 1:
        places = ", ".join(relative_userspace_path(item.path) for item in found)
        raise ValueError(f"content_name_conflict:{kind}:{needle}:{places}")
    return found[0] if found else None


def resolve_write_root(
    kind: str,
    module: str,
    *,
    get_record: Callable[[str], Optional[ModuleRecord]],
) -> ContentRoot:
    """脚手架写目标。``module`` 为空时写到 ``userspace/extension/<kind>/``。"""
    key = str(kind or "").strip()
    if key not in CONTENT_KINDS:
        raise ValueError(f"unknown_content_kind:{key}")
    rel = _KIND_REL[key]
    mod = str(module or "").strip()
    if not mod:
        return ContentRoot(
            kind=key,
            path=(ProjectContext.path.get_extension_root() / rel).resolve(),
            module="",
            source="extension",
        )
    rec = get_record(mod)
    if rec is None:
        raise ValueError("module_not_found")
    if rec.package != "custom" or rec.typed_kind:
        raise ValueError("module_not_custom_code")
    if not rec.enabled or rec.health != "ok":
        raise ValueError("module_not_active")
    return ContentRoot(
        kind=key,
        path=(rec.root / "core" / rel).resolve(),
        module=rec.name,
        source="custom_module",
    )


def content_import_name(content_path: Path) -> Optional[str]:
    """把 userspace 下的内容路径收成 import 名。"""
    resolved = content_path.resolve()
    userspace = ProjectContext.path.get_userspace_root().resolve()
    try:
        rel = resolved.relative_to(userspace)
    except ValueError:
        rel = None
    if rel is not None:
        parts = [p for p in rel.parts if p and p != "."]
        if not parts:
            return None
        return "userspace." + ".".join(parts)
    project = ProjectContext.path.get_project_root().resolve()
    try:
        rel = resolved.relative_to(project)
    except ValueError:
        return None
    parts = [p for p in rel.parts if p and p != "."]
    if not parts:
        return None
    return ".".join(parts)


def relative_userspace_path(content_path: Path) -> str:
    """相对 userspace 的 posix 路径（展示用）。"""
    userspace = ProjectContext.path.get_userspace_root().resolve()
    resolved = content_path.resolve()
    try:
        return resolved.relative_to(userspace).as_posix()
    except ValueError:
        return resolved.as_posix()


__all__ = [
    "list_content_roots",
    "list_content_root_paths",
    "resolve_named_dir",
    "resolve_write_root",
    "relative_userspace_path",
    "content_import_name",
]

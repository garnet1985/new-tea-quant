"""启用 custom 模块的内容根聚合（tables / contracts / post_process 等）。

契约见 ``docs/backlog/user_extensibility/CUSTOM_MODULE_CONTENT.md``。
只扫描启用的 custom 代码模块；不读扁平 ``userspace/extensions/``。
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
    CONTENT_KINDS,
)

# kind → 相对模块根的路径段
_KIND_REL: Dict[str, Path] = {
    CONTENT_KIND_TABLES: Path("tables"),
    CONTENT_KIND_DATA_CONTRACT: Path("data_contract"),
    CONTENT_KIND_DATA_SOURCE: Path("data_source"),
    CONTENT_KIND_POST_PROCESS_ADAPTERS: Path("post_process") / "adapters",
    CONTENT_KIND_POST_PROCESS_PROCESSORS: Path("post_process") / "post_processors",
    CONTENT_KIND_SERIES_RELATION: Path("series_relation"),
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
    """按装配序返回启用 custom 代码模块的内容根。

    ``require_exists=True``（默认）只返回目录已存在的根；
    脚手架解析写目标时可 ``False``，以便在模块下创建子树。
    """
    key = str(kind or "").strip()
    if key not in CONTENT_KINDS:
        raise ValueError(f"unknown_content_kind:{key}")
    rel = _KIND_REL[key]
    roots: List[ContentRoot] = []
    seen: set[Path] = set()

    for rec in _active_custom_code_modules(active_records):
        candidate = (rec.root / rel).resolve()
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
    """在聚合根中按名找子目录（或带 marker 的条目）；先出现者胜。"""
    needle = str(name or "").strip()
    if not needle:
        return None

    def _ok(entry: Path) -> bool:
        if is_entry is not None:
            return is_entry(entry)
        if marker_file:
            return entry.is_dir() and (entry / marker_file).is_file()
        return entry.is_dir()

    for root in list_content_roots(
        kind,
        active_records=active_records,
        require_exists=True,
    ):
        entry = root.path / needle
        if _ok(entry):
            return ContentRoot(
                kind=kind,
                path=entry,
                module=root.module,
                source=root.source,
            )
    return None


def resolve_write_root(
    kind: str,
    module: str,
    *,
    get_record: Callable[[str], Optional[ModuleRecord]],
) -> ContentRoot:
    """脚手架写目标：必须是启用的 custom 代码模块。"""
    key = str(kind or "").strip()
    if key not in CONTENT_KINDS:
        raise ValueError(f"unknown_content_kind:{key}")
    mod = str(module or "").strip()
    if not mod:
        raise ValueError("module_required")
    rec = get_record(mod)
    if rec is None:
        raise ValueError("module_not_found")
    if rec.package != "custom" or rec.typed_kind:
        raise ValueError("module_not_custom_code")
    if not rec.enabled or rec.health != "ok":
        raise ValueError("module_not_active")
    rel = _KIND_REL[key]
    return ContentRoot(
        kind=key,
        path=(rec.root / rel).resolve(),
        module=rec.name,
        source="custom_module",
    )


def relative_userspace_path(content_path: Path) -> str:
    """相对 userspace 的 posix 路径（展示用）。"""
    from core.infra.project_context import ProjectContext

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
]

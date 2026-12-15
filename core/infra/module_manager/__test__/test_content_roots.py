"""Custom 模块内容根聚合（无扁平 extensions 兼容）。"""

from __future__ import annotations

from pathlib import Path

import pytest

from core.infra.module_manager import (
    CONTENT_KIND_POST_PROCESS_ADAPTERS,
    CONTENT_KIND_TABLES,
    ModuleManager,
)
from core.infra.module_manager.contracts import ModuleRecord
from core.infra.module_manager.core import content_roots as content_roots_mod


def _custom_rec(name: str, root: Path, *, enabled: bool = True) -> ModuleRecord:
    return ModuleRecord(
        name=name,
        package="custom",
        group="tools",
        version="0.1.0",
        min_compatible_core="0.6.0",
        description="",
        display_title=None,
        root=root,
        enabled=enabled,
        can_disable=True,
        health="ok",
    )


def test_list_content_roots_custom_only(tmp_path: Path) -> None:
    mod_root = tmp_path / "modules" / "demo_ext"
    adapters = mod_root / "post_process" / "adapters"
    adapters.mkdir(parents=True)
    (adapters / "notify").mkdir()
    (adapters / "notify" / "adapter.py").write_text("#", encoding="utf-8")

    roots = content_roots_mod.list_content_roots(
        CONTENT_KIND_POST_PROCESS_ADAPTERS,
        active_records=[_custom_rec("demo_ext", mod_root)],
    )
    assert len(roots) == 1
    assert roots[0].module == "demo_ext"
    assert roots[0].source == "custom_module"
    assert roots[0].path == adapters.resolve()


def test_disabled_module_excluded(tmp_path: Path) -> None:
    mod_root = tmp_path / "mod"
    tables = mod_root / "tables"
    tables.mkdir(parents=True)
    roots = content_roots_mod.list_content_roots(
        CONTENT_KIND_TABLES,
        active_records=[_custom_rec("off", mod_root, enabled=False)],
    )
    assert roots == []


def test_resolve_write_root_requires_active_custom(tmp_path: Path) -> None:
    mod_root = tmp_path / "mod"
    mod_root.mkdir()
    rec = _custom_rec("demo_ext", mod_root)

    def get(name: str):
        return rec if name == "demo_ext" else None

    root = content_roots_mod.resolve_write_root(
        CONTENT_KIND_TABLES, "demo_ext", get_record=get
    )
    assert root.module == "demo_ext"
    assert root.path == (mod_root / "tables").resolve()

    with pytest.raises(ValueError, match="module_required"):
        content_roots_mod.resolve_write_root(CONTENT_KIND_TABLES, "", get_record=get)

    with pytest.raises(ValueError, match="module_not_found"):
        content_roots_mod.resolve_write_root(
            CONTENT_KIND_TABLES, "missing", get_record=get
        )


def test_facade_list_content_roots_smoke() -> None:
    roots = ModuleManager.list_content_roots(CONTENT_KIND_TABLES)
    assert isinstance(roots, list)
    for r in roots:
        assert r.kind == CONTENT_KIND_TABLES
        assert r.source == "custom_module"
        assert r.module

"""init_userspace 安装前的空壳判定。"""

from __future__ import annotations

from pathlib import Path

from core.infra.setup.core.steps.init_userspace.install import (
    _is_hollow_userspace,
    _is_userspace_structure_ready,
)


def _write(path: Path, content: str = "x") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def test_progress_leftover_under_system_ntq_is_hollow(tmp_path: Path) -> None:
    root = tmp_path / "userspace"
    _write(root / "system" / ".ntq" / "tmp" / "progress" / "install.json", "{}")
    assert not _is_userspace_structure_ready(root)
    assert _is_hollow_userspace(root)


def test_legacy_root_ntq_is_hollow(tmp_path: Path) -> None:
    root = tmp_path / "userspace"
    _write(root / ".ntq" / "trace" / "installation_id", "id")
    assert _is_hollow_userspace(root)


def test_ready_userspace_is_not_hollow(tmp_path: Path) -> None:
    root = tmp_path / "userspace"
    _write(root / "system" / "config" / "database" / "common.json", "{}")
    _write(root / "system" / ".ntq" / "tmp" / "progress" / "install.json", "{}")
    assert _is_userspace_structure_ready(root)
    assert not _is_hollow_userspace(root)


def test_partial_userspace_with_readme_is_conflict(tmp_path: Path) -> None:
    root = tmp_path / "userspace"
    _write(root / "README.md", "keep me")
    _write(root / "system" / ".ntq" / "tmp" / "progress" / "install.json", "{}")
    assert not _is_hollow_userspace(root)

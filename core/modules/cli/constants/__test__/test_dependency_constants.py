"""CLI 模块级依赖检测常量。"""

from __future__ import annotations

from core.modules.cli.constants import COMPILATION_REQUIRED_PACKAGES, ONLY_BINARY_INSTALL


def test_only_binary_is_frozenset() -> None:
    assert "numpy" in ONLY_BINARY_INSTALL
    assert isinstance(ONLY_BINARY_INSTALL, frozenset)


def test_compilation_hints() -> None:
    assert "uvloop" in COMPILATION_REQUIRED_PACKAGES
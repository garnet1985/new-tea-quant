"""CmdLayout facade — public entry for CLI layout helpers.

Namespaces other than ``icon`` load lazily so ``import CmdLayout`` /
``CmdLayout.icon`` stay free of PyYAML (mic CI host is bare Python).
"""

from __future__ import annotations

from typing import Any

from .icon.icon import IconNamespace


class _LazyNamespace:
    """Descriptor: import the real namespace class on first access."""

    __slots__ = ("_loader", "_cached")

    def __init__(self, loader):
        self._loader = loader
        self._cached = None

    def __get__(self, obj: Any, owner: Any = None) -> Any:
        if self._cached is None:
            self._cached = self._loader()
        return self._cached


class CmdLayout:
    """CmdLayout module facade for CLI report rendering helpers."""

    icon = IconNamespace
    bar_chart = _LazyNamespace(
        lambda: __import__(
            "core.infra.cmd_layout.bar_chart.bar_chart",
            fromlist=["BarChartNamespace"],
        ).BarChartNamespace
    )
    title = _LazyNamespace(
        lambda: __import__(
            "core.infra.cmd_layout.title.title",
            fromlist=["TitleNamespace"],
        ).TitleNamespace
    )
    table = _LazyNamespace(
        lambda: __import__(
            "core.infra.cmd_layout.table.table",
            fromlist=["TableNamespace"],
        ).TableNamespace
    )
    text = _LazyNamespace(
        lambda: __import__(
            "core.infra.cmd_layout.text.text",
            fromlist=["TextNamespace"],
        ).TextNamespace
    )


__all__ = ["CmdLayout"]

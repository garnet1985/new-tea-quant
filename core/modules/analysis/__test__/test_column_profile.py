"""ColumnProfiler — reusable column summary（内部；Facade 不再导出 summarize_column）。"""

from __future__ import annotations

from core.modules.analysis.core.classical.column_profile import ColumnProfiler


def test_summarize_column_constant_numeric() -> None:
    out = ColumnProfiler.summarize([1.0, 1.0, 1.0])
    assert out["role"] == "constant"
    assert out["dtype"] == "numeric"
    assert out["value"] == 1.0


def test_summarize_column_varying_numeric() -> None:
    out = ColumnProfiler.summarize([1.0, 2.0, 3.0])
    assert out["role"] == "varying"
    assert out["dtype"] == "numeric"
    assert out["unique_count"] == 3

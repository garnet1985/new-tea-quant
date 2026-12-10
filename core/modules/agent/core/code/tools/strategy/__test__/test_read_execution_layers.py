"""C4：read_execution_report 一次读多层。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

import pytest

from core.modules.agent.core.code.infra.present.present import (
    record_tool_seen,
    resolve_present_scenario,
)
from core.modules.agent.core.code.tools.strategy import read_reports as rr


def _write_layer(folder: Path, version: str, layer: str, summary: Dict[str, Any]) -> None:
    path = folder / "results" / "simulations" / version / layer
    path.mkdir(parents=True, exist_ok=True)
    (path / "overall_report.json").write_text(
        json.dumps(
            {
                "summary": summary,
                "backtest_period": {"start_date": "20200101", "end_date": "20201231"},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


def test_read_execution_layers_one_call(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    folder = tmp_path / "strategies" / "demo"
    folder.mkdir(parents=True)
    (folder / "meta.yaml").write_text("key: demo\n", encoding="utf-8")
    _write_layer(folder, "1", "enum", {"total_opportunities": 12, "trigger_stocks": 3})
    _write_layer(
        folder,
        "1",
        "price",
        {"win_rate": 55.0, "total_investments": 10, "annual_return": 0.1},
    )

    monkeypatch.setattr(
        rr,
        "strategy_folder",
        lambda key: (folder, f"strategies/{key}"),
    )
    monkeypatch.setattr(
        rr,
        "parse_strategy_key",
        lambda arguments, only=None: str(arguments.get("key") or ""),
    )
    monkeypatch.setattr(rr, "_strategy_meta", lambda _folder: {"key": "demo"})
    monkeypatch.setattr(rr, "_settings_snapshot", lambda _folder: {})
    monkeypatch.setattr(rr, "_inside", lambda _root, path: True)

    out = rr.read_execution_report({"key": "demo", "layers": ["enum", "price"]})
    assert out.get("ok") is True
    assert "layers" in out
    assert out["layers"]["enum"]["summary"]["total_opportunities"] == 12
    assert out["layers"]["price"]["summary"]["win_rate"] == 55.0
    assert out.get("layer") == "price"

    seen: list = []
    stamped = dict(out)
    stamped["kind"] = "execution"
    record_tool_seen(seen, "read_report", stamped)
    layers = {row.get("layer") for row in seen}
    assert layers == {"enum", "price"}
    assert resolve_present_scenario("帮我回测怎么样", seen) == "backtest_price"


def test_layers_rejects_with_layer() -> None:
    out = rr.read_execution_report(
        {"key": "demo", "layer": "price", "layers": ["enum", "price"]}
    )
    assert out.get("ok") is False

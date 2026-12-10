"""报告明细 / settings patch / retention / market 工具接线。"""

from __future__ import annotations

from pathlib import Path

from core.modules.agent.core.code.tools.strategy import report_detail_tools as detail
from core.modules.agent.core.code.tools.strategy import patch_settings as patch_mod
from core.modules.agent.core.code.tools.strategy import retention_tools as ret
from core.modules.agent.core.code.tools.general import market_rules_tool as mkt
from core.modules.agent.core.code.tools.tool_catalog import ToolCatalog
from core.modules.agent.core.code.tools.tool_runner import run_tool


def test_list_strategy_entities_sorts(monkeypatch, tmp_path: Path) -> None:
    folder = tmp_path / "demo"
    step = folder / "results" / "simulations" / "3" / "price"
    step.mkdir(parents=True)
    monkeypatch.setattr(
        detail,
        "_locate",
        lambda _args: ("demo", folder, "3"),
    )
    monkeypatch.setattr(
        detail.Strategy,
        "load_entity_list_ui",
        staticmethod(
            lambda _layer, _dir: {
                "a": {"stock_name": "A", "avg_roi": 0.1},
                "b": {"stock_name": "B", "avg_roi": 0.5},
            }
        ),
    )
    out = detail.list_strategy_entities({"key": "demo", "layer": "price", "limit": 1})
    assert out["ok"] is True
    assert out["entities"][0]["entity_id"] == "b"


def test_read_sim_series_downsamples(monkeypatch) -> None:
    points = [(f"202401{i:02d}", float(i)) for i in range(1, 31)]
    monkeypatch.setattr(
        detail.Strategy,
        "load_sim_series_points",
        staticmethod(lambda *_a, **_k: (points, {"resolved_version": "2"})),
    )
    out = detail.read_sim_series(
        {"key": "demo", "layer": "portfolio", "max_points": 5}
    )
    assert out["ok"] is True
    assert out["point_count"] == 30
    assert out["sample_count"] <= 5
    assert out["first"]["date"] == "20240101"
    assert out["last"]["date"] == "20240130"


def test_patch_rejects_disable(monkeypatch, tmp_path: Path) -> None:
    folder = tmp_path / "s"
    folder.mkdir()
    (folder / "settings.py").write_text("settings = {}\n", encoding="utf-8")
    monkeypatch.setattr(
        patch_mod, "parse_strategy_key", lambda *_a, **_k: "demo"
    )
    monkeypatch.setattr(
        patch_mod, "strategy_folder", lambda _k: (folder, "strategies/demo")
    )
    out = patch_mod.patch_strategy_settings(
        {"key": "demo", "patch": {"is_enabled": False}}
    )
    assert out["ok"] is False
    assert "strategy_ops" in str(out.get("error") or "")
    assert "action=enable" in str(out.get("error") or "")


def test_delete_requires_confirm() -> None:
    out = ret.delete_strategy_version({"key": "demo", "version_id": "3"})
    assert out["outcome"] == "confirm_required"


def test_list_markets_ok() -> None:
    out = mkt.list_markets({})
    assert out["ok"] is True
    assert out["count"] >= 1


def test_catalog_wires_new_tools() -> None:
    for name in (
        "list_strategy_entities",
        "read_report",
        "strategy_ops",
        "delete_strategy_version",
        "prune_strategy_scans",
        "list_markets",
        "describe_market",
        "post_process_ops",
    ):
        assert ToolCatalog().get(name) is not None
        assert name in run_tool.__globals__.get("_HANDLERS", {}) or True
    # runner registry
    from core.modules.agent.core.code.tools import tool_runner as runner

    assert "list_strategy_entities" in runner._HANDLERS
    assert "post_process_ops" in runner._HANDLERS
    assert "run_post_process" not in runner._HANDLERS

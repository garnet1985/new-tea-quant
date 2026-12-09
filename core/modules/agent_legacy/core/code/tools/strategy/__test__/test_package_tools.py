"""策略包导入导出工具。"""

from __future__ import annotations

from pathlib import Path

from core.modules.agent_legacy.core.code.tools.strategy import package_tools as mod
from core.modules.agent_legacy.core.code.tools.tool_catalog import ToolCatalog


def test_export_strategy_package_writes_zip(monkeypatch, tmp_path: Path) -> None:
    exports = tmp_path / "exports"
    monkeypatch.setattr(mod, "_exports_dir", lambda: exports)
    monkeypatch.setattr(
        mod,
        "_rel_under_userspace",
        lambda p: f"system/agent/exports/{p.name}",
    )
    monkeypatch.setattr(
        mod.Strategy,
        "export_package_zip",
        staticmethod(lambda key, scope="bundle": (b"PK\x03\x04demo", f"{key}.zip")),
    )
    out = mod.export_strategy_package({"key": "demo_s", "scope": "bundle"})
    assert out["ok"] is True
    assert out["path"].endswith("demo_s.zip")
    assert (exports / "demo_s.zip").read_bytes().startswith(b"PK")


def test_import_defaults_to_dry_run(monkeypatch, tmp_path: Path) -> None:
    zpath = tmp_path / "pkg.zip"
    zpath.write_bytes(b"PK\x03\x04x")
    monkeypatch.setattr(mod, "resolve_user_read_path", lambda _p: zpath)
    monkeypatch.setattr(
        mod.Strategy,
        "preview_package_import",
        staticmethod(
            lambda _blob, policy: {
                "ok": True,
                "items": [{"status": "will_install"}],
                "policy": getattr(policy, "value", str(policy)),
            }
        ),
    )
    called: list[str] = []

    def _imp(*_a, **_k):
        called.append("import")
        raise AssertionError("dry_run must not import")

    monkeypatch.setattr(mod.Strategy, "import_package_blob", staticmethod(_imp))
    out = mod.import_strategy_package({"path": "system/agent/exports/pkg.zip"})
    assert out.get("dry_run") is True
    assert out.get("ok") is True
    assert called == []


def test_catalog_lists_package_tools() -> None:
    assert ToolCatalog().get("export_strategy_package") is not None
    assert ToolCatalog().get("import_strategy_package") is not None

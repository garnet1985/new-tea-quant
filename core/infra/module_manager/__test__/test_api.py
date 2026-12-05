from core.infra.module_manager import ModuleManager
from core.infra.module_manager.contracts import ModuleRecord


def test_facade_exports():
    assert ModuleManager.__name__ == "ModuleManager"


def test_catalog_includes_self_and_ai():
    names = {m["name"] for m in ModuleManager.catalog()}
    assert "infra.module_manager" in names
    assert "infra.ai" in names
    ai = next(m for m in ModuleManager.catalog() if m["name"] == "infra.ai")
    assert ai["package"] == "core"
    assert ai["can_disable"] is False
    assert ai["enabled"] is True


def test_get_and_find_dir():
    rec = ModuleManager.get("infra.ai")
    assert isinstance(rec, ModuleRecord)
    assert rec.root.is_dir()
    assert ModuleManager.find_dir("infra.ai") == rec.root


def test_set_enabled_rejects_system(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "core.infra.module_manager.core.scanner.enabled_state_path",
        lambda: tmp_path / "module_enabled.yaml",
    )
    try:
        ModuleManager.set_enabled("infra.ai", False)
        raise AssertionError("expected ValueError")
    except ValueError as exc:
        assert str(exc) == "module_not_custom"

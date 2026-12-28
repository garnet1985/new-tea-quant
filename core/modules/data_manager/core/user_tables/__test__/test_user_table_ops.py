"""UserTableOps：userspace scaffold + core 守卫。"""

from __future__ import annotations

from pathlib import Path

import pytest

from core.infra.module_manager.contracts import ModuleRecord
from core.modules.data_manager import DataManager
from core.modules.data_manager.core.user_tables import UserTableOps


def _rec(name: str, root: Path) -> ModuleRecord:
    return ModuleRecord(
        name=name,
        package="custom",
        group="tools",
        version="0.1.0",
        min_compatible_core="0.6.0",
        description="",
        display_title=None,
        root=root,
        enabled=True,
        can_disable=True,
        health="ok",
    )


@pytest.fixture()
def tables_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Path]:
    mod_root = tmp_path / "modules" / "demo_ext"
    mod_root.mkdir(parents=True)
    tables_mod = mod_root / "core" / "tables"
    templates = tmp_path / "system" / "templates"
    template = templates / "tables" / "empty_table"
    template.mkdir(parents=True)
    (template / "schema.py").write_text(
        'schema = {\n'
        '    "storage_domain": "strategy",\n'
        '    "kind": "data",\n'
        '    "name": "cust_data_empty_table",\n'
        '    "primaryKey": "id",\n'
        '    "fields": [{"name": "id", "type": "varchar", "length": 64,\n'
        '                "isRequired": True, "nullable": False}],\n'
        '}\n',
        encoding="utf-8",
    )
    (template / "model.py").write_text(
        "from core.infra.db.contracts import DbBaseModel\n"
        "from .schema import schema as _schema\n"
        "class EmptyTableModel(DbBaseModel):\n"
        "    def load_schema(self):\n"
        "        return _schema\n"
        "    def __init__(self, db=None):\n"
        "        super().__init__(_schema['name'], db)\n",
        encoding="utf-8",
    )
    rec = _rec("demo_ext", mod_root)
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.path.get_table_scaffold_template",
        lambda: template,
    )
    monkeypatch.setattr(
        "core.infra.module_manager.ModuleManager.get",
        staticmethod(lambda name: rec if name == "demo_ext" else None),
    )
    monkeypatch.setattr(
        "core.infra.module_manager.ModuleManager.list_active",
        staticmethod(lambda: [rec]),
    )
    monkeypatch.setattr(
        "core.infra.module_manager.ModuleManager.list_active_code_modules",
        staticmethod(lambda: [rec]),
    )
    return {"mod_root": mod_root, "tables": tables_mod, "template": template}


def test_scaffold_user_table(tables_env: dict[str, Path]) -> None:
    out = DataManager.scaffold_user_table(
        key="my_signals", module="demo_ext", kind="data"
    )
    assert out.get("ok") is True, out
    dest = tables_env["tables"] / "my_signals"
    assert (dest / "schema.py").is_file()
    assert "cust_data_my_signals" in (dest / "schema.py").read_text(encoding="utf-8")
    assert "MySignalsModel" in (dest / "model.py").read_text(encoding="utf-8")


def test_scaffold_defaults_to_extension(
    tables_env: dict[str, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    extension = tmp_path / "extension"
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.path.get_extension_root",
        staticmethod(lambda: extension),
    )
    out = DataManager.scaffold_user_table(key="x", module="")
    assert out.get("ok") is True, out
    assert (extension / "tables" / "x" / "schema.py").is_file()


def test_scaffold_rejects_sys_name(tables_env: dict[str, Path]) -> None:
    out = DataManager.scaffold_user_table(
        key="bad", module="demo_ext", table_name="sys_data_stock_list"
    )
    assert out.get("ok") is False
    assert out.get("requires_confirm") is True
    assert not (tables_env["tables"] / "bad").exists()


def test_write_rejects_sys_schema(tables_env: dict[str, Path]) -> None:
    assert (
        DataManager.scaffold_user_table(key="safe", module="demo_ext").get("ok")
        is True
    )
    out = DataManager.write_user_table_files(
        key="safe",
        schema_py=(
            'schema = {\n'
            '  "storage_domain": "data",\n'
            '  "kind": "data",\n'
            '  "name": "sys_data_hack",\n'
            '  "primaryKey": "id",\n'
            '  "fields": [{"name": "id", "type": "varchar", "length": 8,\n'
            '              "isRequired": True, "nullable": False}],\n'
            '}\n'
        ),
    )
    assert out.get("ok") is False
    assert "系统表" in str(out.get("error") or "")


def test_refuse_core_structural() -> None:
    blocked = UserTableOps.refuse_core_structural("sys_data_stock_list")
    assert blocked is not None
    assert blocked.get("requires_confirm") is True
    assert UserTableOps.refuse_core_structural("cust_data_ok") is None

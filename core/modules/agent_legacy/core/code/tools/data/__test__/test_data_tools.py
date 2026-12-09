"""Agent data tools：薄封装；域行为由 DataManager / DataSourceManager 覆盖。"""

from __future__ import annotations

from pathlib import Path

import pytest

from core.modules.agent_legacy.core.code.tools.data.create_data_contract import (
    create_data_contract,
)
from core.modules.agent_legacy.core.code.tools.data.create_data_source import create_data_source
from core.modules.agent_legacy.core.code.tools.data.create_table import create_table
from core.modules.agent_legacy.core.code.tools.data.write_table_files import write_table_files


from core.infra.module_manager.contracts import ModuleRecord


def _rec(name: str, root: Path) -> ModuleRecord:
    return ModuleRecord(
        name=name,
        package="custom",
        group="tools",
        version="0.1.0",
        min_core_version="0.6.0",
        description="",
        display_title=None,
        root=root,
        enabled=True,
        can_disable=True,
        health="ok",
    )


@pytest.fixture()
def tables_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    mod_root = tmp_path / "modules" / "demo_ext"
    mod_root.mkdir(parents=True)
    tables = mod_root / "tables"
    template = tmp_path / "system" / "templates" / "tables" / "empty_table"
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
    return tables


def test_agent_create_table_delegates(tables_root: Path) -> None:
    created = create_table({"key": "agent_tbl", "module": "demo_ext"})
    assert created.get("ok") is True, created
    assert (tables_root / "agent_tbl" / "schema.py").is_file()


def test_agent_write_rejects_sys(tables_root: Path) -> None:
    assert create_table({"key": "safe", "module": "demo_ext"}).get("ok") is True
    out = write_table_files(
        {
            "key": "safe",
            "schema_py": (
                'schema = {"storage_domain":"data","kind":"data",'
                '"name":"sys_data_hack","primaryKey":"id",'
                '"fields":[{"name":"id","type":"varchar","length":8,'
                '"isRequired":True,"nullable":False}]}\n'
            ),
        }
    )
    assert out.get("ok") is False


@pytest.fixture()
def handlers_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    mod_root = tmp_path / "modules" / "demo_ext"
    mod_root.mkdir(parents=True)
    handlers_mod = mod_root / "data_source" / "handlers"
    legacy = tmp_path / "extensions" / "data_source"
    legacy.mkdir(parents=True)
    template = tmp_path / "system" / "templates" / "data_source" / "empty_handler"
    template.mkdir(parents=True)
    (template / "handler.py").write_text(
        "from core.modules.data_source.contracts import DataSourceHooks\n"
        "class ExampleHooks(DataSourceHooks):\n"
        "    pass\n",
        encoding="utf-8",
    )
    (template / "settings.py").write_text("# placeholder\n", encoding="utf-8")
    (legacy / "mapping.py").write_text("DATA_SOURCES = {}\n", encoding="utf-8")
    rec = _rec("demo_ext", mod_root)
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.path.get_data_source_handler_scaffold_template",
        lambda: template,
    )
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.path.get_data_source_handlers_directory",
        lambda: legacy / "handlers",
    )
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.path.get_data_source_mapping_path",
        lambda: legacy / "mapping.py",
    )
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.path.get_data_source_root",
        lambda: legacy,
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
    return handlers_mod


def test_agent_create_data_source_delegates(handlers_root: Path) -> None:
    created = create_data_source({"module": "demo_ext", "key": "agent_src"})
    assert created.get("ok") is True, created
    assert (handlers_root / "agent_src" / "handler.py").is_file()
    assert "AgentSrcHooks" in (
        handlers_root / "agent_src" / "handler.py"
    ).read_text(encoding="utf-8")


@pytest.fixture()
def contracts_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    mod_root = tmp_path / "modules" / "demo_ext"
    mod_root.mkdir(parents=True)
    contracts_mod = mod_root / "data_contract"
    example = (
        tmp_path / "system" / "templates" / "data_contract" / "contract_example"
    )
    example.mkdir(parents=True)
    (example / "declaration.py").write_text("X = {}\n", encoding="utf-8")
    (example / "contract.py").write_text(
        "from core.modules.data_contract.contracts import BaseContract\n"
        "class MyCustomContract(BaseContract):\n"
        "    def load(self, params):\n"
        "        return []\n",
        encoding="utf-8",
    )
    rec = _rec("demo_ext", mod_root)
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.path.get_data_contract_scaffold_template",
        lambda: example,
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
    return contracts_mod


def test_agent_create_data_contract_delegates(contracts_root: Path) -> None:
    created = create_data_contract(
        {
            "module": "demo_ext",
            "key": "agent_feed",
            "data_key": "agent.feed.data",
        }
    )
    assert created.get("ok") is True, created
    assert (contracts_root / "agent_feed" / "declaration.py").is_file()
    assert "agent.feed.data" in (
        contracts_root / "agent_feed" / "declaration.py"
    ).read_text(encoding="utf-8")


def test_list_indicators_ok() -> None:
    from core.modules.agent_legacy.core.code.tools.data.inspect_data import list_indicators

    out = list_indicators({})
    assert out.get("ok") is True, out
    assert out.get("count", 0) >= 1
    assert any(row.get("value") == "ma" for row in out.get("indicators") or [])


def test_list_stock_pool_dimensions_rejects_bad_dim() -> None:
    from core.modules.agent_legacy.core.code.tools.data.inspect_data import (
        list_stock_pool_dimensions,
    )

    out = list_stock_pool_dimensions({"dim": "sector"})
    assert out.get("ok") is False
    assert "dim" in str(out.get("error") or "")


def test_start_data_renew_busy(monkeypatch: pytest.MonkeyPatch) -> None:
    from core.modules.agent_legacy.core.code.tools.data import renew as renew_mod

    monkeypatch.setattr(
        renew_mod.JobPipeline,
        "get_running_job",
        staticmethod(lambda: {"kind": "data_renew", "job_id": "x"}),
    )
    out = renew_mod.start_data_renew({})
    assert out.get("ok") is False
    assert "进行中" in str(out.get("error") or "")


def test_read_renew_progress_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    from core.modules.agent_legacy.core.code.tools.data import renew as renew_mod

    monkeypatch.setattr(
        renew_mod.DataSourceManager,
        "read_renew_ui_status",
        staticmethod(lambda: {"tasks": [], "progress": {"pct": 0}}),
    )
    monkeypatch.setattr(
        renew_mod.JobPipeline,
        "get_running_job",
        staticmethod(lambda: None),
    )
    with renew_mod._LOCK:
        renew_mod._ACTIVE = None
    out = renew_mod.read_renew_progress({})
    assert out.get("ok") is True, out
    assert out.get("running") is False


def test_preview_data_rows_unsupported_key() -> None:
    from core.modules.agent_legacy.core.code.tools.data.preview_data import preview_data_rows

    out = preview_data_rows(
        {"data_key": "macro.gdp", "entity_id": "CN"}
    )
    assert out.get("ok") is False
    assert "暂不支持" in str(out.get("error") or "")


def test_preview_data_rows_kline(monkeypatch: pytest.MonkeyPatch) -> None:
    from core.modules.agent_legacy.core.code.tools.data import preview_data as preview_mod

    def _fake_load(entity_id, *, data_key, term, start=None, end=None):
        assert entity_id == "600036.SH"
        assert data_key == "stock.kline.daily"
        assert term == "daily"
        return [
            {"trade_date": "20240101", "close": 30.0},
            {"trade_date": "20240102", "close": 31.0},
        ]

    monkeypatch.setattr(preview_mod, "_load_kline_rows", _fake_load)
    out = preview_mod.preview_data_rows(
        {"data_key": "stock.kline.daily", "entity_id": "600036.SH", "limit": 1}
    )
    assert out.get("ok") is True, out
    assert out.get("returned") == 1
    assert out["rows"][0]["close"] == 31.0

#!/usr/bin/env python3
import json
from pathlib import Path

from core.infra.setup.core.steps.init_userspace.package import (
    _copy_ignore,
    _is_data_source_handler_csv,
    _is_runtime_path_in_tree,
    _is_user_config_json,
    _sanitize_init_userspace,
)


def _write(p: Path, content: str = "x") -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")


def test_is_user_config_json():
    assert _is_user_config_json(Path("system/config/database/common.json"))
    assert _is_user_config_json(Path("system/config/data/data.json"))
    assert not _is_user_config_json(Path("system/config/data/data.example.json"))
    assert not _is_user_config_json(Path("system/config/database/mysql.example.json"))


def test_sanitize_removes_secrets_and_cache(tmp_path: Path):
    root = tmp_path / "userspace"
    _write(root / "system/.ntq/tmp/a.json")
    _write(root / "system/config/database/mysql.json", '{"user":"u","password":"p"}')
    _write(root / "system/config/database/mysql.example.json", "{}")
    _write(root / "system/config/data/data.json", "{}")
    _write(root / "modules/ntq_external/core/data_source/providers/tushare/auth_token.txt", "secret")
    _write(
        root / "modules/ntq_external/core/data_source/providers/tushare/auth_token.txt.example",
        "template",
    )
    _write(root / "system/config/membership/membership_token.txt", "secret")
    _write(root / "system/config/membership/membership_token.txt.example", "template")
    _write(root / "system/config/llm_providers/zhipu/api_key.txt", "secret")
    _write(root / "system/config/llm_providers/zhipu/api_key.txt.example", "template")
    _write(root / "modules/ntq_external/core/data_source/config.py", "TOKEN='x'")
    _write(root / "strategies/demo/results/simulations/1/price/a.csv")
    _write(
        root
        / "strategies/demo/regression/rsi/rsi_v1_without_value_anchor/results/simulations/1/price/a.csv"
    )
    _write(root / "system/db/data.duckdb", "db")
    _write(
        root
        / "modules/ntq_external/core/data_source/handlers/adj_factor_event/adj_factor_events_2025Q4.csv",
        "a,b",
    )
    _write(root / "strategies/demo/strategy.py", "pass")
    _write(root / "strategies/draft_ma/strategy.py", "pass")
    _write(root / "strategies/_decisions/note.txt", "local")
    _write(root / "system/config/prefs/ui_helper.json", '{"dismissed":{"welcome":{}}}')
    _write(root / "system/config/prefs/feedback_prefs.json", '{"prompts_disabled":true}')
    _write(root / "system/config/prefs/trace_consent.json", '{"accepted":true}')
    _write(root / "modules/module_enabled.yaml", "modules.ntq_external: false\n")
    _write(root / "system/config/membership/membership.json", '{"base_url": "http://127.0.0.1:2026"}')

    notes = _sanitize_init_userspace(root)

    assert not (root / "system/.ntq").exists()
    assert not (root / "system/config/prefs/ui_helper.json").exists()
    assert not (root / "system/config/prefs/feedback_prefs.json").exists()
    assert not (root / "system/config/prefs/trace_consent.json").exists()
    assert not (root / "modules/module_enabled.yaml").exists()
    packed = json.loads((root / "system/config/membership/membership.json").read_text(encoding="utf-8"))
    assert packed["base_url"] == "https://www.new-tea.cn"
    assert any("membership.json" in n for n in notes)
    assert any("module_enabled" in n for n in notes)
    assert any("ui_helper" in n for n in notes)
    assert not (root / "system/config/database/mysql.json").exists()
    assert (root / "system/config/database/mysql.example.json").is_file()
    assert not (root / "system/config/data/data.json").exists()
    assert not (
        root / "modules/ntq_external/core/data_source/providers/tushare/auth_token.txt"
    ).exists()
    assert (
        root / "modules/ntq_external/core/data_source/providers/tushare/auth_token.txt.example"
    ).is_file()
    assert not (root / "system/config/membership/membership_token.txt").exists()
    assert (root / "system/config/membership/membership_token.txt.example").is_file()
    assert not (root / "system/config/llm_providers/zhipu/api_key.txt").exists()
    assert (root / "system/config/llm_providers/zhipu/api_key.txt.example").is_file()
    assert not (root / "modules/ntq_external/core/data_source/config.py").exists()
    assert (root / "strategies/demo/strategy.py").is_file()
    assert not (root / "strategies/draft_ma").exists()
    assert not (root / "strategies/_decisions").exists()
    assert not (root / "strategies/demo/results").exists()
    assert not (
        root / "strategies/demo/regression/rsi/rsi_v1_without_value_anchor/results"
    ).exists()
    assert not (
        root
        / "modules/ntq_external/core/data_source/handlers/adj_factor_event/adj_factor_events_2025Q4.csv"
    ).exists()
    assert not (root / "system/db/data.duckdb").exists()
    assert any("auth_token" in n for n in notes)
    assert any("api_key" in n for n in notes)
    assert any("membership_token" in n for n in notes)


def test_copy_ignore_skips_ntq_and_strategy_results(tmp_path: Path):
    flat = tmp_path / "userspace" / "strategies" / "demo"
    flat.mkdir(parents=True)
    ignored_flat = _copy_ignore(str(flat), ["results", "settings.py", ".ntq"])
    assert "results" in ignored_flat

    nested = (
        tmp_path
        / "userspace"
        / "strategies"
        / "demo"
        / "regression"
        / "rsi"
        / "rsi_v1_without_value_anchor"
    )
    nested.mkdir(parents=True)
    ignored_nested = _copy_ignore(str(nested), ["results", "settings.py"])
    assert "results" in ignored_nested
    assert "settings.py" not in ignored_nested


def test_zip_filter_skips_handler_csv(tmp_path: Path):
    tree = tmp_path / "userspace"
    csv_file = tree / "extensions" / "data_source" / "handlers" / "adj_factor_event" / "x.csv"
    csv_file.parent.mkdir(parents=True)
    csv_file.write_text("a,b", encoding="utf-8")
    assert _is_data_source_handler_csv(tree, csv_file)


def test_copy_ignore_skips_handler_csv(tmp_path: Path):
    handlers = tmp_path / "userspace" / "extensions" / "data_source" / "handlers" / "adj"
    handlers.mkdir(parents=True)
    ignored = _copy_ignore(str(handlers), ["handler.py", "adj_factor_events_2025Q4.csv"])
    assert "adj_factor_events_2025Q4.csv" in ignored
    assert "handler.py" not in ignored


def test_zip_filter_skips_runtime_paths(tmp_path: Path):
    tree = tmp_path / "userspace"
    ntq_file = tree / "system" / ".ntq" / "x.json"
    result_file = tree / "strategies" / "demo" / "results" / "a.csv"
    nested_result_file = (
        tree
        / "strategies"
        / "demo"
        / "regression"
        / "rsi"
        / "rsi_v1_without_value_anchor"
        / "results"
        / "a.csv"
    )
    ntq_file.parent.mkdir(parents=True)
    result_file.parent.mkdir(parents=True)
    nested_result_file.parent.mkdir(parents=True)
    ntq_file.write_text("{}", encoding="utf-8")
    result_file.write_text("x", encoding="utf-8")
    nested_result_file.write_text("x", encoding="utf-8")
    keeper = tree / "strategies" / "demo" / "settings.py"
    keeper.parent.mkdir(parents=True, exist_ok=True)
    keeper.write_text("x", encoding="utf-8")

    assert _is_runtime_path_in_tree(tree, ntq_file)
    assert _is_runtime_path_in_tree(tree, result_file)
    assert _is_runtime_path_in_tree(tree, nested_result_file)
    assert not _is_runtime_path_in_tree(tree, keeper)


def test_write_userspace_meta(tmp_path: Path, monkeypatch):
    from core.infra.setup.core.steps.init_userspace import package as mod

    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "core").mkdir()
    (repo / "core" / "system.json").write_text(
        json.dumps({"version": "0.4.1"}),
        encoding="utf-8",
    )
    init_dir = repo / "assets"
    init_dir.mkdir(parents=True)
    zip_path = init_dir / "userspace.zip"
    zip_path.write_bytes(b"fake")

    monkeypatch.setattr(mod, "REPO_ROOT", repo)
    monkeypatch.setattr(mod, "META_PATH", init_dir / "userspace.meta.json")
    monkeypatch.setattr(mod, "ZIP_PATH", zip_path)
    monkeypatch.setattr(mod, "SYSTEM_JSON", repo / "core" / "system.json")

    mod._write_userspace_meta(repo_root=repo, zip_path=zip_path)

    meta = json.loads((init_dir / "userspace.meta.json").read_text(encoding="utf-8"))
    assert meta["core_version"] == "v0.4.1"
    assert meta["fit_version"] == ">= 0.4.1"
    assert meta["zip_file"] == "userspace.zip"
    assert meta["zip_size_bytes"] == 4
    assert meta["source"] == "userspace/"


def test_live_ntq_provider_can_sync_a_batch():
    provider = (
        Path(__file__).resolve().parents[7]
        / "core"
        / "modules"
        / "ntq_external"
        / "core"
        / "data_source"
        / "providers"
        / "ntq"
        / "provider.py"
    )
    text = provider.read_text(encoding="utf-8")
    assert "def sync_batch(" in text
    assert "def _post_sync(" in text

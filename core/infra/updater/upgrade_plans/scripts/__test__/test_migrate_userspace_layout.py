"""旧 userspace 布局迁到 extension / system 新路径。"""

from __future__ import annotations

from pathlib import Path

from core.infra.updater.upgrade_plans.scripts.migrate_userspace_layout import (
    migrate_userspace,
)


def _write(path: Path, text: str = "x") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def test_migrate_old_userspace_layout(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    userspace = repo / "userspace"
    _write(userspace / "tags" / "demo" / "cap" / "settings.py", "settings = {}\n")
    _write(
        userspace / "modules" / "ntq_demo" / "tables" / "market_total_mv" / "schema.py",
        "schema = {}\n",
    )
    _write(
        userspace
        / "modules"
        / "ntq_demo"
        / "data_contract"
        / "market_total_mv"
        / "declaration.py",
        "from userspace.modules.ntq_demo.data_contract.data_keys import USER_DATA_KEY\n",
    )
    _write(
        userspace
        / "modules"
        / "ntq_series_relation"
        / "series_relation"
        / "banks"
        / "settings.py",
        "settings = {}\n",
    )
    _write(userspace / "system" / "config" / "data.json", "{}\n")
    _write(userspace / "system" / "config" / "worker.json", "{}\n")
    _write(userspace / "system" / "config" / "membership.json", '{"base_url":"https://new-tea.cn"}\n')
    _write(userspace / "system" / "prefs" / "ui_helper.json", "{}\n")
    _write(userspace / "system" / "membership" / "membership_token.txt", "token\n")
    _write(userspace / "system" / "backup" / "README.md", "backup\n")
    _write(userspace / "system" / "agent" / "prompts" / "work.md", "hi\n")
    _write(userspace / "system" / "agent" / "lab" / "runs.jsonl", "{}\n")
    _write(userspace / "system" / "config" / "module_enabled.yaml", "modules.demo: true\n")
    _write(userspace / ".ntq" / "tmp" / "a.json", "{}\n")
    _write(userspace / "system" / "run_status" / "run-1" / "status.json", "{}\n")
    _write(
        userspace
        / "modules"
        / "mine"
        / "tables"
        / "foo"
        / "schema.py",
        "schema = {}\n",
    )
    token_src = (
        userspace
        / "modules"
        / "ntq_external"
        / "data_source"
        / "providers"
        / "tushare"
        / "auth_token.txt"
    )
    _write(token_src, "secret\n")

    migrate_userspace(userspace, repo_root=repo)

    assert (userspace / "extension" / "tags" / "demo" / "cap" / "settings.py").is_file()
    assert (userspace / "extension" / "tables" / "market_total_mv" / "schema.py").is_file()
    decl = (
        userspace / "extension" / "data_contract" / "market_total_mv" / "declaration.py"
    ).read_text(encoding="utf-8")
    assert "userspace.extension.data_contract" in decl
    assert (userspace / "extension" / "series_relation" / "banks" / "settings.py").is_file()
    assert (userspace / "system" / "config" / "data" / "data.json").is_file()
    assert (userspace / "system" / "config" / "worker" / "worker.json").is_file()
    assert (userspace / "system" / "config" / "prefs" / "ui_helper.json").is_file()
    assert (userspace / "system" / "config" / "membership" / "membership.json").is_file()
    assert (userspace / "system" / "config" / "membership" / "membership_token.txt").is_file()
    assert (userspace / "system" / "db" / "backup" / "README.md").is_file()
    assert (userspace / "extension" / "agent" / "prompts" / "work.md").is_file()
    assert (userspace / "system" / ".ntq" / "agent" / "lab" / "runs.jsonl").is_file()
    assert (userspace / "modules" / "module_enabled.yaml").is_file()
    assert (userspace / "system" / ".ntq" / "tmp" / "a.json").is_file()
    assert (userspace / "system" / ".ntq" / "run_status" / "run-1" / "status.json").is_file()
    assert (userspace / "modules" / "mine" / "core" / "tables" / "foo" / "schema.py").is_file()
    token_dest = (
        repo
        / "core"
        / "modules"
        / "ntq_external"
        / "core"
        / "data_source"
        / "providers"
        / "tushare"
        / "auth_token.txt"
    )
    assert token_dest.read_text(encoding="utf-8") == "secret\n"
    assert not (userspace / "tags").exists()
    assert not (userspace / "modules" / "ntq_demo").exists()
    assert not (userspace / "modules" / "ntq_external").exists()
    assert not (userspace / ".ntq").exists()

    migrate_userspace(userspace, repo_root=repo)
    assert (userspace / "extension" / "tags" / "demo" / "cap" / "settings.py").is_file()

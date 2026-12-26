"""把旧 userspace 布局迁到 strategies / extension / modules / system。"""

from __future__ import annotations

import shutil
from pathlib import Path
from core.infra.updater.core.orchestrator import helper

_MODULE_CONTENT = (
    ("tables", "tables"),
    ("data_contract", "data_contract"),
    ("data_source", "data_source"),
    ("series_relation", "series_relation"),
    ("tags", "tags"),
)

_IMPORT_REWRITES = (
    (
        "userspace.modules.ntq_demo.post_process.adapters",
        "userspace.extension.adapters",
    ),
    ("userspace.modules.ntq_demo.data_contract", "userspace.extension.data_contract"),
    ("userspace.modules.ntq_demo.data_source", "userspace.extension.data_source"),
    ("userspace/modules/ntq_demo/", "userspace/extension/"),
)


def run(repo_root: Path, context: dict) -> None:
    _ = context
    userspace = helper.resolve_userspace_root(Path(repo_root))
    migrate_userspace(userspace, repo_root=Path(repo_root))


def migrate_userspace(userspace: Path, *, repo_root: Path) -> None:
    userspace = userspace.resolve()
    extension = userspace / "extension"
    extension.mkdir(parents=True, exist_ok=True)

    _move(userspace / "tags", extension / "tags")
    _move(
        userspace / "modules" / "ntq_series_relation" / "series_relation",
        extension / "series_relation",
    )
    _move_demo(userspace, extension)
    _move_official_secrets(userspace, repo_root)
    _remove_tree(userspace / "modules" / "ntq_demo")
    _remove_tree(userspace / "modules" / "ntq_series_relation")
    _remove_tree(userspace / "modules" / "ntq_external")
    _move_custom_module_content(userspace / "modules")
    _move_config(userspace)
    _move_agent(userspace)
    _move_runtime(userspace)
    _rewrite_extension_imports(extension)


def _move_demo(userspace: Path, extension: Path) -> None:
    demo = userspace / "modules" / "ntq_demo"
    if not demo.is_dir():
        return
    _move(demo / "tables", extension / "tables")
    _move(demo / "data_contract", extension / "data_contract")
    _move(demo / "data_source", extension / "data_source")
    _move(demo / "post_process" / "adapters", extension / "adapters")
    _move(demo / "post_process" / "post_processors", extension / "post_processors")


def _move_official_secrets(userspace: Path, repo_root: Path) -> None:
    old_roots = (
        userspace / "modules" / "ntq_external" / "data_source" / "providers",
        userspace / "modules" / "ntq_external" / "core" / "data_source" / "providers",
    )
    dest_root = (
        repo_root
        / "core"
        / "modules"
        / "ntq_external"
        / "core"
        / "data_source"
        / "providers"
    )
    for old_root in old_roots:
        if not old_root.is_dir():
            continue
        for src in old_root.rglob("*"):
            if not src.is_file():
                continue
            if src.name not in {"auth_token.txt", "config.py", "token.txt"}:
                continue
            dest = dest_root / src.relative_to(old_root)
            if dest.exists():
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dest))


def _move_custom_module_content(modules_root: Path) -> None:
    if not modules_root.is_dir():
        return
    for module_dir in sorted(modules_root.iterdir()):
        if not module_dir.is_dir() or module_dir.name.startswith((".", "__")):
            continue
        core = module_dir / "core"
        for src_name, dest_name in _MODULE_CONTENT:
            _move(module_dir / src_name, core / dest_name)
        _move(module_dir / "post_process" / "adapters", core / "adapters")
        _move(
            module_dir / "post_process" / "post_processors",
            core / "post_processors",
        )


def _move_config(userspace: Path) -> None:
    config = userspace / "system" / "config"
    config.mkdir(parents=True, exist_ok=True)
    _move(config / "data.json", config / "data" / "data.json")
    _move(config / "data.example.json", config / "data" / "data.example.json")
    _move(config / "worker.json", config / "worker" / "worker.json")
    _move(userspace / "system" / "prefs", config / "prefs")
    membership = config / "membership"
    membership.mkdir(parents=True, exist_ok=True)
    _move(config / "membership.json", membership / "membership.json")
    _merge_dir(userspace / "system" / "membership", membership)
    _move(userspace / "system" / "backup", userspace / "system" / "db" / "backup")
    _move(config / "module_enabled.yaml", userspace / "modules" / "module_enabled.yaml")


def _move_agent(userspace: Path) -> None:
    agent = userspace / "system" / "agent"
    if not agent.is_dir():
        return
    dest = userspace / "extension" / "agent"
    dest.mkdir(parents=True, exist_ok=True)
    for name in ("tools", "templates", "prompts", "exports", "README.md"):
        _move(agent / name, dest / name)
    _move(agent / "lab", userspace / "system" / ".ntq" / "agent" / "lab")
    _remove_if_empty(agent)


def _move_runtime(userspace: Path) -> None:
    dest = userspace / "system" / ".ntq"
    dest.mkdir(parents=True, exist_ok=True)
    _merge_dir(userspace / ".ntq", dest)
    _move(userspace / "system" / "run_status", dest / "run_status")


def _rewrite_extension_imports(extension: Path) -> None:
    if not extension.is_dir():
        return
    for path in extension.rglob("*"):
        if path.suffix not in {".py", ".md"} or not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        updated = text
        for old, new in _IMPORT_REWRITES:
            updated = updated.replace(old, new)
        if updated != text:
            path.write_text(updated, encoding="utf-8")


def _move(src: Path, dest: Path) -> None:
    if not src.exists():
        return
    if dest.exists():
        if src.is_dir() and dest.is_dir():
            _merge_dir(src, dest)
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(dest))


def _merge_dir(src: Path, dest: Path) -> None:
    if not src.is_dir():
        return
    dest.mkdir(parents=True, exist_ok=True)
    for item in list(src.iterdir()):
        target = dest / item.name
        if target.exists():
            if item.is_dir() and target.is_dir():
                _merge_dir(item, target)
            continue
        shutil.move(str(item), str(target))
    _remove_if_empty(src)


def _remove_tree(path: Path) -> None:
    if path.is_dir():
        shutil.rmtree(path)
    elif path.exists():
        path.unlink()


def _remove_if_empty(path: Path) -> None:
    if path.is_dir() and not any(path.iterdir()):
        path.rmdir()

"""BE ``__performance__`` 开发基准入口（供 CLI ``be_perf_*``；勿从产品路径调用）。"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path
from types import ModuleType
from typing import Any, Optional, Tuple


def _cmd_dir() -> Path:
    return Path(__file__).resolve().parent / "__performance__" / "scripts" / "cmd"


def _ensure_cmd_on_path() -> Path:
    """``__performance__/scripts/cmd`` 仍用兄弟 import；仅在本模块内插入 path。"""
    cmd = _cmd_dir().resolve()
    key = str(cmd)
    if key not in sys.path:
        sys.path.insert(0, key)
    return cmd


def _load_cmd(name: str) -> ModuleType:
    _ensure_cmd_on_path()
    return importlib.import_module(name)


def seed_db(db: str, *, reuse: bool = True) -> None:
    """注入临时库（duckdb / mysql / postgresql）。"""
    key = str(db or "").strip().lower()
    db_mod = _load_cmd("db_creation")
    if key == "duckdb":
        db_mod.create_duckdb(reuse=reuse)
    elif key == "mysql":
        db_mod.create_mysql(reuse=reuse)
    elif key in {"postgresql", "pgsql"}:
        db_mod.create_postgresql(reuse=reuse)
    else:
        raise ValueError(f"未知 db: {db!r}")


def run(mode: str, *, db: str = "duckdb") -> int:
    """跑 entity_based / slice_based 基准分档。"""
    run_mod = _load_cmd("run")
    kind = str(mode or "").strip()
    return int(run_mod.main([kind, "--db", str(db)]))


def clear_all() -> int:
    """清理 ``__performance__`` 生成物。"""
    clean_mod = _load_cmd("clean_up")
    return int(clean_mod.main(["--all"]))


def import_cmd_modules() -> Tuple[Any, Any, Any]:
    """返回 ``(db_creation, run, clean_up)``；测试或进阶调用用。"""
    return _load_cmd("db_creation"), _load_cmd("run"), _load_cmd("clean_up")

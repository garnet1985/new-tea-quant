#!/usr/bin/env python3
"""
应用升级 CLI 入口。

须从 ``userspace/system/updater/run_apply.py`` 启动（由 ``Updater.runtime.sync_orchestrator`` 写入），
勿在升级过程中 import ``core.infra.updater.core.orchestrator.pipeline``。

开发时可在仓库根执行::

    python core/infra/updater/core/orchestrator/run_apply.py

安装后::

    python userspace/system/updater/run_apply.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

_UPDATER_DIR = Path(__file__).resolve().parent
if str(_UPDATER_DIR) not in sys.path:
    sys.path.insert(0, str(_UPDATER_DIR))


def _repo_root_from_updater_dir(updater_dir: Path) -> Path:
    u = updater_dir.resolve()
    if u.name == "updater" and u.parent.name == "system":
        return u.parent.parent.parent.resolve()
    if u.name == "orchestrator":
        return u.parents[4].resolve()
    return u.parent.resolve()


def _ensure_repo_on_path() -> None:
    """Slow renew 等需 import core.*；直跑 run_apply 时未必有 PYTHONPATH。"""
    root_s = str(_repo_root_from_updater_dir(_UPDATER_DIR))
    if root_s not in sys.path:
        sys.path.insert(0, root_s)
    env_pp = os.environ.get("PYTHONPATH", "")
    parts = [p for p in env_pp.split(os.pathsep) if p]
    if root_s not in parts:
        os.environ["PYTHONPATH"] = os.pathsep.join([root_s, *parts]) if parts else root_s


_ensure_repo_on_path()

from upgrade_entry import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main())

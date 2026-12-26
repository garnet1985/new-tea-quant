#!/usr/bin/env python3
"""
安装流程步骤：导入演示数据（向导中可跳过；CLI 默认执行）。
"""
from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

_REPO_ROOT = next(
    p
    for p in Path(__file__).resolve().parents
    if (p / "install.py").is_file() and (p / "core" / "system.json").is_file()
)
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))
os.chdir(_REPO_ROOT)

from core.infra.setup.core.shared.env import NewTeaQuantSetup
from core.infra.setup.core.steps.import_data.installer import SetupDataInstaller

NewTeaQuantSetup.ensure_venv_for_setup_step(__file__)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="导入演示数据包（userspace/system/.ntq/packages/demo）"
    )
    parser.add_argument("--force", action="store_true", help="忽略清单并全量重导")
    return parser.parse_args()


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    args = _parse_args()
    # 深步骤 / CI 直跑：补默认 env；父进程已写入时 setdefault 不覆盖。
    from core.infra.setup.core.shared.data_session import (
        ensure_default_session_env,
        get_data_session_provider,
    )
    from core.infra.setup.core.shared.package_fetch import (
        ensure_default_fetcher_env,
        get_package_fetcher,
    )

    ensure_default_fetcher_env()
    ensure_default_session_env()
    try:
        from core.modules.ntq_external.setup_bridge import wire_setup_package_fetcher

        wire_setup_package_fetcher()
    except ImportError:
        pass
    try:
        from core.modules.data_manager.setup_bridge import wire_setup_data_session

        wire_setup_data_session()
    except ImportError:
        pass
    get_package_fetcher()
    get_data_session_provider()
    inst = SetupDataInstaller(table_prefix="")
    inst.run(force=args.force, remove_extract=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

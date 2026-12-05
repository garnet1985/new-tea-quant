"""把 DataManager 接到 Setup 导表会话（入口组装；setup 本身不 import 本模块）。"""

from __future__ import annotations

import os
from typing import Any

from core.infra.setup.constants import DATA_SESSION_ENV, DEFAULT_DATA_SESSION_SPEC
from core.infra.setup.core.shared.data_session import set_data_session_provider
from core.modules.data_manager import DataManager

# install.py / 子进程步骤默认加载本对象（与 setup.constants SSOT 对齐）。
PROVIDER_SPEC = DEFAULT_DATA_SESSION_SPEC


class _DataSessionProvider:
    @staticmethod
    def open(*, is_verbose: bool = False) -> Any:
        return DataManager(is_verbose=is_verbose)

    @staticmethod
    def reset() -> None:
        DataManager.reset_instance()


provider = _DataSessionProvider()


def wire_setup_data_session() -> None:
    """进程内注入；并写入环境变量供安装子进程继承。"""
    os.environ.setdefault(DATA_SESSION_ENV, PROVIDER_SPEC)
    set_data_session_provider(provider)

"""可选导表会话钩子（由入口注入；setup 不依赖 modules.data_manager）。"""

from __future__ import annotations

import importlib
import os
from typing import Any, Optional, Protocol

# 环境变量：``module:attr``，子进程安装步骤可读（install.py / CLI 设置）。
from core.infra.setup.constants import DATA_SESSION_ENV, DEFAULT_DATA_SESSION_SPEC


class DataSessionProvider(Protocol):
    """打开 / 重置安装导表用的数据会话（实现通常包一层 ``DataManager``）。"""

    def open(self, *, is_verbose: bool = False) -> Any: ...

    def reset(self) -> None: ...


_provider: Optional[DataSessionProvider] = None


def ensure_default_session_env() -> None:
    """写入默认导表会话 spec，供子进程 / 深步骤懒加载。"""
    os.environ.setdefault(DATA_SESSION_ENV, DEFAULT_DATA_SESSION_SPEC)


def set_data_session_provider(provider: Optional[DataSessionProvider]) -> None:
    """进程内注册导表会话；传 ``None`` 清除。"""
    global _provider
    _provider = provider


def get_data_session_provider() -> Optional[DataSessionProvider]:
    """已注入的 provider；若无则尝试从 ``NTQ_SETUP_DATA_SESSION`` 加载一次。"""
    global _provider
    if _provider is not None:
        return _provider
    loaded = _load_provider_from_env()
    if loaded is not None:
        _provider = loaded
    return _provider


def require_data_session(*, is_verbose: bool = False) -> tuple[DataSessionProvider, Any]:
    """返回 ``(provider, session)``；未注入时抛错。"""
    provider = get_data_session_provider()
    if provider is None:
        raise RuntimeError(missing_data_session_message())
    return provider, provider.open(is_verbose=is_verbose)


def _load_provider_from_env() -> Optional[DataSessionProvider]:
    spec = str(os.environ.get(DATA_SESSION_ENV) or "").strip()
    if not spec or ":" not in spec:
        return None
    mod_name, _, attr = spec.partition(":")
    mod_name = mod_name.strip()
    attr = attr.strip()
    if not mod_name or not attr:
        return None
    try:
        mod = importlib.import_module(mod_name)
        obj = getattr(mod, attr, None)
    except Exception:
        return None
    open_fn = getattr(obj, "open", None)
    reset_fn = getattr(obj, "reset", None)
    if not callable(open_fn) or not callable(reset_fn):
        return None
    return obj  # type: ignore[return-value]


def missing_data_session_message() -> str:
    return (
        "未注册安装导表会话。"
        "请由入口注入 DataSessionProvider，"
        f"或设置环境变量 {DATA_SESSION_ENV}=module:attr。"
    )

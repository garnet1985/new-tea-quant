"""DataSessionProvider 注入：setup 无 data_manager 硬依赖。"""

from __future__ import annotations

from pathlib import Path

import pytest

from core.infra.project_context import ProjectContext
from core.infra.setup import Setup
from core.infra.setup.core.shared import data_session as ds

pytestmark = pytest.mark.force_run


@pytest.fixture
def userspace(tmp_path: Path, monkeypatch):
    us = tmp_path / "userspace"
    us.mkdir()
    monkeypatch.setenv("NTQ_USERSPACE_ROOT", str(us))
    monkeypatch.delenv(ds.DATA_SESSION_ENV, raising=False)
    ProjectContext.cache.clear_userspace_cache()
    ds.set_data_session_provider(None)
    yield us
    ds.set_data_session_provider(None)
    ProjectContext.cache.clear_userspace_cache()


def test_require_without_provider_errors(userspace: Path) -> None:
    with pytest.raises(RuntimeError, match="未注册安装导表会话"):
        ds.require_data_session()


def test_injected_provider_open_reset(userspace: Path) -> None:
    opened = {"n": 0}
    reset = {"n": 0}

    class FakeSession:
        db = object()

        def initialize(self) -> None:
            return None

    class FakeProvider:
        def open(self, *, is_verbose: bool = False):
            opened["n"] += 1
            opened["verbose"] = is_verbose
            return FakeSession()

        def reset(self) -> None:
            reset["n"] += 1

    Setup.runtime.set_data_session_provider(FakeProvider())
    provider, session = ds.require_data_session(is_verbose=False)
    assert opened["n"] == 1
    assert opened["verbose"] is False
    assert session.db is not None
    provider.reset()
    assert reset["n"] == 1


def test_env_lazy_load(userspace: Path, monkeypatch) -> None:
    monkeypatch.setenv(
        ds.DATA_SESSION_ENV,
        "core.modules.data_manager.setup_bridge:provider",
    )
    provider = ds.get_data_session_provider()
    assert provider is not None
    assert callable(provider.open)
    assert callable(provider.reset)

"""TraceConfigService userspace / env override behavior."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.infra.trace.core.defaults import TraceDefaults
from core.infra.trace.core.services.config_service import TraceConfigService

pytestmark = pytest.mark.force_run


def test_userspace_trace_json_overrides_target(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg_dir = tmp_path / "config"
    cfg_dir.mkdir()
    (cfg_dir / "trace.json").write_text(
        json.dumps({"target_url": "https://from-file.example/traces", "timeout_sec": 4.5}),
        encoding="utf-8",
    )
    from core.infra.project_context import ProjectContext

    monkeypatch.setattr(
        ProjectContext.path,
        "get_user_config_root",
        staticmethod(lambda: cfg_dir),
    )
    monkeypatch.delenv("NTQ_TRACE_ENDPOINT", raising=False)
    monkeypatch.delenv("NTQ_TRACE_TIMEOUT", raising=False)

    cfg = TraceConfigService.load()
    assert cfg.target_url == "https://from-file.example/traces"
    assert cfg.timeout_sec == 4.5


def test_env_beats_userspace_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from core.infra.project_context import ProjectContext

    cfg_dir = tmp_path / "config"
    cfg_dir.mkdir()
    (cfg_dir / "trace.json").write_text(
        json.dumps({"target_url": "https://from-file.example/traces"}),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        ProjectContext.path,
        "get_user_config_root",
        staticmethod(lambda: cfg_dir),
    )
    monkeypatch.setenv("NTQ_TRACE_ENDPOINT", "https://from-env.example/traces")

    cfg = TraceConfigService.load()
    assert cfg.target_url == "https://from-env.example/traces"


def test_github_actions_skips_trace(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("NTQ_TRACE_SKIP", raising=False)
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    assert TraceConfigService.should_skip() is True
    assert TraceConfigService.is_enabled() is False


def test_defaults_have_no_website_url() -> None:
    assert not hasattr(TraceDefaults, "TARGET_URL")
    assert "target_url" not in TraceDefaults.as_dict()


def test_registered_endpoint_supplies_target(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from core.infra.trace.core.services.endpoint_service import TraceEndpointService

    pytest.importorskip("userspace.modules.ntq_external")
    from userspace.modules.ntq_external.conf.site_target import trace_url
    from userspace.modules.ntq_external.track import register_trace_endpoint

    from core.infra.project_context import ProjectContext

    # 运行时地址走 site_target.trace_url()；reset 后需重新 register_trace_endpoint()。
    TraceEndpointService.reset()
    monkeypatch.delenv("NTQ_TRACE_ENDPOINT", raising=False)
    monkeypatch.setattr(
        ProjectContext.path,
        "get_user_config_root",
        staticmethod(lambda: tmp_path),
    )
    register_trace_endpoint()
    cfg = TraceConfigService.load()
    assert cfg.target_url == trace_url()
    assert cfg.target_url

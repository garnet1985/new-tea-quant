"""Project-wide pytest hooks.

Refactor freeze has been lifted: tests run by default.

Environment-dependent or intentionally deferred cases should use
``pytest.mark.skip`` / ``skipif`` with an explicit reason (missing
tools/data on CI, STALE API, etc.).
"""
from __future__ import annotations

import os

import pytest


class TraceHttpBlock:
    """pytest 下 Trace 上报一律视为成功，不打真实网络。"""

    @staticmethod
    def post(*args, **kwargs) -> bool:
        return True


class FeedbackHttpBlock:
    """pytest 下 Feedback 上报一律视为成功，不打真实网络。"""

    @staticmethod
    def post(*args, **kwargs) -> bool:
        return True


def pytest_configure(config: pytest.Config) -> None:
    # Kept for backward compatibility with existing ``force_run`` markers.
    config.addinivalue_line(
        "markers",
        "force_run: historical opt-in during refactor freeze (no longer required)",
    )


def _ntq_rebind_userspace() -> None:
    """丢掉外置绑定并绑回当前 env / 默认根（含 modules、extensions）。"""
    from core.infra.project_context import ProjectContext

    ProjectContext.cache.clear_userspace_cache()
    ProjectContext.path.get_userspace_root()


@pytest.fixture(autouse=True)
def ntq_reset_userspace_bind():
    """各用例结束后解绑外置 userspace，避免 ``import userspace.extensions`` 落到空临时根。"""
    yield
    try:
        _ntq_rebind_userspace()
    except Exception:
        pass


@pytest.fixture(autouse=True)
def ntq_block_trace_http(monkeypatch: pytest.MonkeyPatch) -> None:
    # 先复位绑定，再 import 官网层（避免上一例的空临时根仍占着 ``userspace``）。
    try:
        _ntq_rebind_userspace()
    except Exception:
        pass
    try:
        from core.modules.ntq_external.track import register_trace_endpoint

        register_trace_endpoint()
    except ImportError:
        # 无官网层时仍登记假地址，避免 consent/track 用例因缺 target_url 整段 noop。
        from core.infra.trace import Trace

        Trace.register_endpoint(
            "https://pytest.invalid/api/v1/traces",
            setup_without_consent=True,
        )
    # Import concrete modules first: dotted-path setattr fails when the
    # ``services`` package is not yet loaded under ``core.infra.trace.core``.
    from core.infra.trace.core.services import client_service as trace_client

    monkeypatch.setattr(
        trace_client.TraceClientService,
        "post",
        staticmethod(TraceHttpBlock.post),
    )
    try:
        from core.modules.ntq_external.feedback.core.services import (
            client_service as feedback_client,
        )
    except ImportError:
        return
    monkeypatch.setattr(
        feedback_client.FeedbackClientService,
        "post",
        staticmethod(FeedbackHttpBlock.post),
    )


def _live_ai_enabled() -> bool:
    return os.environ.get("NTQ_AI_LIVE") == "1"


@pytest.fixture(autouse=True)
def ntq_block_live_ai(monkeypatch: pytest.MonkeyPatch) -> None:
    """默认禁止 UT 打远端补全 / 网页搜索；真网冒烟须 ``NTQ_AI_LIVE=1``。"""
    if _live_ai_enabled():
        return
    from core.infra.ai import AiChannel
    from core.infra.ai.contracts import AiError

    def _blocked_complete_http(*_args, **_kwargs):
        raise AiError(
            "pytest 默认禁止请求远端 AI；需要真网时设置 NTQ_AI_LIVE=1"
        )

    # 会员通道走 AiChannel.complete_http；本机 complete 落到 manager.complete_http。
    monkeypatch.setattr(
        AiChannel._manager,
        "complete_http",
        _blocked_complete_http,
    )

    try:
        from core.modules.agent.core.policy.conf import WEB_SEARCH_URL
        from core.modules.agent.core.tools.general import web_search_tool
    except ImportError:
        return

    real_urlopen = web_search_tool.Utils.net.urlopen_https
    search_url = str(WEB_SEARCH_URL or "").strip()

    def _guarded_urlopen(req, *args, **kwargs):
        url = ""
        if hasattr(req, "full_url"):
            url = str(req.full_url or "")
        elif hasattr(req, "get_full_url"):
            url = str(req.get_full_url() or "")
        if search_url and search_url in url:
            raise AiError(
                "pytest 默认禁止请求远端搜索；需要真网时设置 NTQ_AI_LIVE=1"
            )
        return real_urlopen(req, *args, **kwargs)

    monkeypatch.setattr(
        web_search_tool.Utils.net,
        "urlopen_https",
        _guarded_urlopen,
    )

"""Agent routes — 产品路径：会话内 run / 清空会话 / 历史。"""

from flask import Blueprint, request

from core.bff.shared.request import json_payload
from core.bff.shared.response import error, ok

from .implementer import impl as agent_impl

agent_api_bp = Blueprint("agent_api", __name__)


@agent_api_bp.route("/v1/agent/quota", methods=["GET"])
def get_agent_quota():
    """GET /v1/agent/quota — 会员猫粮余额（产品 NTQ AI）。"""
    api = agent_impl.lazy_load()
    return ok(api.ntq_quota())


@agent_api_bp.route("/v1/agent/run", methods=["POST"])
def post_agent_run():
    """POST /v1/agent/run — 同步跑完一句（CLI/兼容）。UI 用 /run/start + /run/progress。"""
    payload = json_payload()
    if not isinstance(payload, dict):
        return error("请求体须为 JSON 对象", 400, code="AGENT_BAD_REQUEST")
    content = str(payload.get("content") or "").strip()
    session_id = str(payload.get("sessionId") or payload.get("session_id") or "").strip() or None
    provider_id = (
        str(payload.get("providerId") or payload.get("provider_id") or "").strip() or None
    )
    api = agent_impl.lazy_load()
    result, err, status = api.run(
        content, session_id=session_id, provider_id=provider_id
    )
    if err:
        code = "AGENT_UNAVAILABLE" if status >= 500 else "AGENT_BAD_REQUEST"
        if status == 429:
            code = "AGENT_QUOTA"
        elif status == 401:
            code = "AGENT_UNAUTHORIZED"
        return error(err, status, code=code)
    return ok(result)


@agent_api_bp.route("/v1/agent/run/start", methods=["POST"])
def post_agent_run_start():
    """POST /v1/agent/run/start — 异步开一轮，立刻返回 turnId（心跳轮询）。"""
    payload = json_payload()
    if not isinstance(payload, dict):
        return error("请求体须为 JSON 对象", 400, code="AGENT_BAD_REQUEST")
    content = str(payload.get("content") or "").strip()
    session_id = str(payload.get("sessionId") or payload.get("session_id") or "").strip() or None
    provider_id = (
        str(payload.get("providerId") or payload.get("provider_id") or "").strip() or None
    )
    api = agent_impl.lazy_load()
    result, err, status = api.start_run(
        content, session_id=session_id, provider_id=provider_id
    )
    if err:
        code = "AGENT_UNAVAILABLE" if status >= 500 else "AGENT_BAD_REQUEST"
        if status == 429:
            code = "AGENT_QUOTA"
        elif status == 401:
            code = "AGENT_UNAUTHORIZED"
        elif status == 409:
            code = "AGENT_BUSY"
        return error(err, status, code=code)
    return ok(result)


@agent_api_bp.route("/v1/agent/run/progress", methods=["GET"])
def get_agent_run_progress():
    """GET /v1/agent/run/progress?turnId= — 读一轮状态；running 时 updatedAt 会心跳刷新。"""
    turn_id = str(
        request.args.get("turnId") or request.args.get("turn_id") or ""
    ).strip()
    api = agent_impl.lazy_load()
    result, err, status = api.run_progress(turn_id)
    if err:
        code = "AGENT_NOT_FOUND" if status == 404 else (
            "AGENT_UNAVAILABLE" if status >= 500 else "AGENT_BAD_REQUEST"
        )
        return error(err, status, code=code)
    return ok(result)


@agent_api_bp.route("/v1/agent/session/focus", methods=["POST"])
def post_agent_session_focus():
    """POST /v1/agent/session/focus — 点架子上的一件，放回栈顶。不调用模型。"""
    payload = json_payload()
    if not isinstance(payload, dict):
        return error("请求体须为 JSON 对象", 400, code="AGENT_BAD_REQUEST")
    session_id = str(payload.get("sessionId") or payload.get("session_id") or "").strip() or None
    task_id = str(payload.get("taskId") or payload.get("task_id") or "").strip()
    api = agent_impl.lazy_load()
    result, err, status = api.focus_pending(task_id, session_id=session_id)
    if err:
        code = "AGENT_UNAVAILABLE" if status >= 500 else "AGENT_BAD_REQUEST"
        return error(err, status, code=code)
    return ok(result)


@agent_api_bp.route("/v1/agent/session/clear", methods=["POST"])
def post_agent_session_clear():
    """POST /v1/agent/session/clear — 清空本机会话对话与局部状态。"""
    payload = json_payload()
    session_id = None
    if isinstance(payload, dict):
        session_id = str(payload.get("sessionId") or payload.get("session_id") or "").strip() or None
    api = agent_impl.lazy_load()
    result, err, status = api.clear_session(session_id)
    if err:
        code = "AGENT_UNAVAILABLE" if status >= 500 else "AGENT_BAD_REQUEST"
        return error(err, status, code=code)
    return ok(result)


@agent_api_bp.route("/v1/agent/session/history", methods=["GET", "POST"])
def agent_session_history():
    """GET|POST /v1/agent/session/history — 本机最近对话，供 UI 刷新后恢复。"""
    payload = json_payload()
    session_id = None
    limit = 20
    if isinstance(payload, dict):
        session_id = str(payload.get("sessionId") or payload.get("session_id") or "").strip() or None
        raw_limit = payload.get("limit")
        if raw_limit is not None:
            try:
                limit = max(1, min(40, int(raw_limit)))
            except (TypeError, ValueError):
                limit = 20
    if session_id is None:
        session_id = str(request.args.get("sessionId") or request.args.get("session_id") or "").strip() or None
    raw_q = request.args.get("limit")
    if raw_q is not None:
        try:
            limit = max(1, min(40, int(raw_q)))
        except (TypeError, ValueError):
            pass
    api = agent_impl.lazy_load()
    result, err, status = api.session_history(session_id, limit=limit)
    if err:
        code = "AGENT_UNAVAILABLE" if status >= 500 else "AGENT_BAD_REQUEST"
        return error(err, status, code=code)
    return ok(result)


@agent_api_bp.route("/v1/agent/settings", methods=["GET"])
def get_agent_settings():
    """GET /v1/agent/settings — 默认 Provider、补充说明、跨会话偏好。"""
    api = agent_impl.lazy_load()
    result, err, status = api.get_settings()
    if err:
        code = "AGENT_UNAVAILABLE" if status >= 500 else "AGENT_BAD_REQUEST"
        return error(err, status, code=code)
    return ok(result)


@agent_api_bp.route("/v1/agent/settings", methods=["PUT"])
def put_agent_settings():
    """PUT /v1/agent/settings — 更新 Agent 产品设置（可部分字段）。"""
    payload = json_payload()
    if not isinstance(payload, dict):
        return error("请求体须为 JSON 对象", 400, code="AGENT_BAD_REQUEST")
    api = agent_impl.lazy_load()
    result, err, status = api.update_settings(payload)
    if err:
        code = "AGENT_UNAVAILABLE" if status >= 500 else "AGENT_BAD_REQUEST"
        return error(err, status, code=code)
    return ok(result)

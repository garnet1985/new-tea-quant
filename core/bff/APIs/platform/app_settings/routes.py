"""App settings routes (userspace database config, etc.)."""

from __future__ import annotations

from flask import Blueprint, request

from core.bff.APIs.platform.locale_text import t
from core.bff.shared.response import error, ok

from . import service as settings_service

settings_api_bp = Blueprint("settings_api", __name__)


@settings_api_bp.route("/v1/settings/database", methods=["GET"])
def get_database_settings():
    """读取合并后的当前库类型与库名（与 ``ProjectContext.config.load_database_config`` 一致）。"""
    return ok(settings_service.get_database_settings())


@settings_api_bp.route("/v1/settings/database", methods=["POST"])
def post_database_settings():
    """写入 ``userspace/config/database/common.json`` 与 ``{type}.json``。"""
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return error(t("bff.platform.body_must_be_object"), 400)
    body, err = settings_service.save_database_settings(payload)
    if err:
        return error(err, 400)
    return ok(body)


@settings_api_bp.route("/v1/settings/data", methods=["GET"])
def get_data_settings():
    """读取合并后的 data.json 关键字段（日期范围 / 样本池 / 回测保留份数）。"""
    return ok(settings_service.get_data_settings())


@settings_api_bp.route("/v1/settings/data", methods=["POST"])
def post_data_settings():
    """写入 ``userspace/config/data.json`` 中的数据范围字段。"""
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return error(t("bff.platform.body_must_be_object"), 400)
    body, err = settings_service.save_data_settings(payload)
    if err:
        return error(err, 400)
    return ok(body)


@settings_api_bp.route("/v1/settings/cache/clear", methods=["POST"])
def post_cache_clear():
    """按勾选项清理 userspace 缓存；长任务忙时返回 409。"""
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return error(t("bff.platform.body_must_be_object"), 400)

    out = settings_service.run_cache_clear(payload)
    if not out.get("ok"):
        err = str(out.get("error") or "")
        if err == "nothing_selected":
            return error(t("bff.settings.cache.nothing_selected"), 400)
        if err == "task_busy":
            label = str(out.get("label") or "").strip()
            if label:
                msg = t("bff.settings.cache.task_busy_with_label", label=label)
            else:
                msg = t("bff.settings.cache.task_busy")
            return error(msg, 409)
        return error(err or t("bff.settings.cache.clear_failed"), 400)
    return ok({"cleared": True, "message": t("bff.settings.cache.cleared")})


@settings_api_bp.route("/v1/settings/trace", methods=["GET"])
def get_trace_settings():
    """读取使用统计（匿名遥测）同意状态。"""
    return ok(settings_service.get_trace_settings())


@settings_api_bp.route("/v1/settings/trace", methods=["POST"])
def post_trace_settings():
    """写入使用统计同意（``enabled`` 布尔值）。"""
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return error(t("bff.platform.body_must_be_object"), 400)
    body, err = settings_service.save_trace_settings(payload)
    if err:
        return error(err, 400)
    return ok(body)


@settings_api_bp.route("/v1/settings/membership", methods=["GET"])
def get_membership_settings():
    """通用凭证是否已装载。响应不含凭证正文。"""
    return ok(settings_service.get_membership_settings())


@settings_api_bp.route("/v1/membership/profile", methods=["GET"])
def get_membership_profile():
    """用本地通用凭证向官网读取用户名、头像和点数。响应不含凭证。"""
    _unavailable = {
        "signed_in": False,
        "register_url": "",
        "name": None,
        "avatar": None,
        "points": None,
        "tier": None,
        "is_pro": False,
        "catfood": None,
        "catfood_free": None,
        "catfood_paid": None,
        "catfood_free_expires_at": None,
        "token_balance": None,
        "currency": None,
        "sync_access": None,
        "reason": "unavailable",
    }
    try:
        from userspace.modules.ntq_external.gate import is_enabled as ntq_enabled
        from userspace.modules.ntq_external.member_profile import member_profile
    except ImportError:
        return ok(_unavailable)
    if not ntq_enabled():
        return ok(_unavailable)
    return ok(member_profile())


@settings_api_bp.route("/v1/membership/catfood-ledger", methods=["GET"])
def get_membership_catfood_ledger():
    """用本地通用凭证向官网读取最近猫粮流水。"""
    limit = request.args.get("limit", 40, type=int)
    try:
        from userspace.modules.ntq_external.gate import is_enabled as ntq_enabled
        from userspace.modules.ntq_external.ai.member_channel import fetch_member_usage
    except ImportError:
        return ok({"items": [], "catfood": None, "currency": "catfood", "available": False})
    if not ntq_enabled():
        return ok({"items": [], "catfood": None, "currency": "catfood", "available": False})
    body = fetch_member_usage(limit=limit if limit else 40)
    if not body:
        return ok({"items": [], "catfood": None, "currency": "catfood", "available": False})
    # 官网可能仍回中文「猫粮」；统一成稳定 code，展示文案由 FED locale 负责
    if isinstance(body, dict) and body.get("currency") in (None, "", "猫粮"):
        body = {**body, "currency": "catfood"}
    return ok({**body, "available": True})


@settings_api_bp.route("/v1/membership/mail-quota", methods=["GET"])
def get_membership_mail_quota():
    """用本地通用凭证向官网读取会员邮件代发额度与规则说明。响应不含凭证。"""
    _mail_unavailable = {
        "available": False,
        "reason": "unavailable",
        "limit": None,
        "used": None,
        "remaining": None,
        "unlimited": False,
        "policy": "",
    }
    try:
        from userspace.modules.ntq_external.gate import is_enabled as ntq_enabled
        from userspace.modules.ntq_external.member_mail_quota import member_mail_quota
    except ImportError:
        return ok(_mail_unavailable)
    if not ntq_enabled():
        return ok(_mail_unavailable)
    return ok(member_mail_quota())


@settings_api_bp.route("/v1/settings/membership", methods=["PUT"])
def put_membership_settings():
    """把官网通用凭证写入 userspace/system/membership/membership_token.txt。"""
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return error(t("bff.platform.body_must_be_object"), 400)
    body, err = settings_service.save_membership_settings(payload)
    if err:
        return error(err, 400)
    return ok(body)


@settings_api_bp.route("/v1/settings/membership", methods=["DELETE"])
def delete_membership_settings():
    """移除已装载的通用凭证。"""
    return ok(settings_service.clear_membership_settings())


@settings_api_bp.route("/v1/settings/feedback", methods=["GET"])
def get_feedback_settings():
    """读取应用内反馈弹窗偏好（与 Trace.consent 无关）。"""
    return ok(settings_service.get_feedback_settings())


@settings_api_bp.route("/v1/settings/feedback", methods=["POST"])
def post_feedback_settings():
    """写入是否关闭反馈弹窗（``prompts_disabled``）。"""
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return error(t("bff.platform.body_must_be_object"), 400)
    body, err = settings_service.save_feedback_settings(payload)
    if err:
        return error(err, 400)
    return ok(body)


@settings_api_bp.route("/v1/feedback/task-success", methods=["POST"])
def post_feedback_task_success():
    """任务成功后记录一次；可能返回 should_prompt。"""
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        payload = {}
    return ok(settings_service.note_feedback_task_success(payload))


@settings_api_bp.route("/v1/feedback", methods=["POST"])
def post_feedback_submit():
    """用户主动提交 thumbs + 可选短文（无需 Trace consent）。"""
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return error(t("bff.platform.body_must_be_object"), 400)
    body, err = settings_service.submit_feedback(payload)
    if err:
        return error(err, 400)
    return ok(body)


@settings_api_bp.route("/v1/feedback/prompt", methods=["POST"])
def post_feedback_prompt_action():
    """弹窗动作：snooze / disable。"""
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return error(t("bff.platform.body_must_be_object"), 400)
    body, err = settings_service.feedback_prompt_action(payload)
    if err:
        return error(err, 400)
    return ok(body)


@settings_api_bp.route("/v1/settings/ui-helper", methods=["GET"])
def get_ui_helper():
    """读取 global helper 关闭账本（不校验 FED 目录）。"""
    return ok(settings_service.get_ui_helper())


@settings_api_bp.route("/v1/settings/ui-helper", methods=["POST"])
def post_ui_helper():
    """关闭一份 help（``helpId`` + ``version`` + ``source``）。"""
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict):
        return error(t("bff.platform.body_must_be_object"), 400)
    body, err = settings_service.save_ui_helper(payload)
    if err:
        return error(err, 400)
    return ok(body)

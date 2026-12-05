"""设置页「导入数据」选包计划（按是否已装载会员凭证）。"""

from __future__ import annotations

from typing import Any, Dict, Optional

from core.infra.setup.core.steps.import_data.data_packages import describe_data_packages

_PACK_KEYS = {
    "demo": "infra.setup.import.pack_demo",
    "member": "infra.setup.import.pack_member",
}


def _t(key: str, **vars: Any) -> str:
    from core.infra.locale import Locale
    from core.infra.locale.constants import missing_message_key

    text = Locale.t(key)
    if text == missing_message_key(key):
        return ""
    for name, value in vars.items():
        text = text.replace("{" + name + "}", str(value))
    return text


def resolve_import_pack_kind(*, membership_configured: Optional[bool] = None) -> str:
    if membership_configured is None:
        from core.infra.membership import Membership

        membership_configured = bool(Membership.status().get("configured"))
    return "member" if membership_configured else "demo"


def build_import_plan() -> Dict[str, Any]:
    """给设置页的导入说明与确认框文案。"""
    from core.infra.membership import Membership

    membership = Membership.status()
    configured = bool(membership.get("configured"))
    kind = resolve_import_pack_kind(membership_configured=configured)
    packages = describe_data_packages()
    pack = (packages.get("packages") or {}).get(kind) or {}
    local_present = bool(pack.get("present"))
    size = str(pack.get("sizeLabel") or "").strip()

    pack_label = _t(_PACK_KEYS.get(kind, "")) or (
        "全 A 股 × 三年（会员包）" if kind == "member" else "约 300 只股票 × 三年（公开演示包）"
    )

    if local_present:
        local_hint = (
            _t("infra.setup.import.local_present_sized", size=size)
            if size
            else _t("infra.setup.import.local_present")
        ) or (
            f"本地已有该数据包{f'（{size}）' if size else ''}，导入时无需重新下载。"
        )
    elif kind == "member":
        local_hint = _t("infra.setup.import.local_missing_member") or (
            "本地尚无会员包，导入时将通过任务管道从官网分卷下载。"
        )
    else:
        local_hint = _t("infra.setup.import.local_missing_demo") or (
            "本地尚无演示包，导入时将从官网下载。"
        )

    warning = None
    if not configured:
        warning = _t("infra.setup.import.warning_no_token") or (
            "若您已是会员：请先到「设置 → 会员」装载凭证，再导入。"
            "未装载将按公开演示包（约 300 股 × 三年）处理。"
        )

    confirm_body = _t("infra.setup.import.confirm_body", pack=pack_label) or (
        f"将导入：{pack_label}。"
        "数据包中的表会被清空后重写，可能覆盖已有行情。"
        "请先退出其他正在使用这个数据库的程序，再继续。"
    )
    if not configured:
        suffix = _t("infra.setup.import.confirm_body_no_token") or (
            " 未检测到会员凭证，这不是全市场会员包。"
        )
        confirm_body = f"{confirm_body}{suffix}"

    return {
        "membershipConfigured": configured,
        "packKind": kind,
        "packLabel": pack_label,
        "localPresent": local_present,
        "localHint": local_hint,
        "warning": warning,
        "usesJobPipeline": kind == "member",
        "confirmTitle": _t("infra.setup.import.confirm_title") or "导入数据？",
        "confirmBody": confirm_body,
        "confirmActionLabel": (
            (_t("infra.setup.import.confirm_action_demo") or "仍导入演示包")
            if not configured
            else (_t("infra.setup.import.confirm_action") or "开始导入")
        ),
        "dataPackages": packages,
    }

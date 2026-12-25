"""Evaluate data source update status for UI catalog."""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Tuple

from core.infra.project_context import ProjectContext
from core.modules.data_contract import ContractIssuer
from core.modules.data_contract.contracts import DATA_KEY
from core.modules.data_manager import DataManager
from core.modules.data_source.core.data_class.config import DataSourceConfig
from core.modules.data_source.core.data_class.handler_mapping import HandlerMapping
from core.modules.data_source.core.service.date_range.date_range_service import needs_renew_work


def _issue_rows(
    data_key: str, *, runtime: Optional[Mapping[str, Any]] = None
) -> List[Dict[str, Any]]:
    contract = ContractIssuer.issue(
        data_key, runtime=dict(runtime) if runtime else None, fill_in_data=True
    )
    data = contract.get_data() if contract.is_loaded else None
    return list(data) if isinstance(data, list) else []


def _format_assumed_end_hint(assumed: str, *, lang: str) -> str:
    """YYYYMMDD → 当前语言可读日；无法解析则原样返回。"""
    raw = str(assumed or "").strip()
    if not (len(raw) == 8 and raw.isdigit()):
        return raw
    year, month, day = raw[:4], int(raw[4:6]), int(raw[6:8])
    if str(lang or "").strip().lower() == "en":
        return f"{year}-{month:02d}-{day:02d}"
    return f"{year}年{month}月{day}日"


def _t(key: str, **vars: Any) -> str:
    from core.infra.locale import Locale
    from core.infra.locale.constants import missing_message_key

    text = Locale.t(key)
    if text == missing_message_key(key):
        return ""
    for name, value in vars.items():
        text = text.replace("{" + name + "}", str(value))
    return text


def _demo_truncation_meta() -> Tuple[bool, str, str]:
    """演示档会员提示：看 ``sync_access==demo``（官网演示包），不是扫描「演示模式」。

    截止日取 ``assumed_latest_completed_trading_date``，本地不硬编码。
    自建数据源且会员档不是 demo 时不会触发。
    """
    try:
        from userspace.modules.ntq_external.gate import is_enabled as ntq_enabled
        from userspace.modules.ntq_external.member_profile import member_profile

        if not ntq_enabled():
            return False, "", ""
        profile = member_profile()
    except Exception:
        return False, "", ""
    if profile.get("sync_access") != "demo":
        return False, "", ""
    from core.infra.locale import Locale

    lang = Locale.get_lang()
    assumed = ProjectContext.config.get_assumed_latest_completed_trading_date() or ""
    label = _format_assumed_end_hint(assumed, lang=lang)
    if label:
        hint = _t("data_source.truncation.demo_until", date=label) or (
            f"官网演示数据截止{label}。"
            if lang != "en"
            else f"Official demo data ends on {label}."
        )
    else:
        hint = _t("data_source.truncation.demo_generic") or (
            "您当前为官网演示数据档，区间由会员档位决定。"
            if lang != "en"
            else "You are on the official website demo data tier; "
            "the range is set by your membership."
        )
    return True, hint, "/settings/membership"


def get_data_end_meta_light() -> Dict[str, Any]:
    """假定最新日展示 + 演示档提示；不做日历/DB 查询（快列）。"""
    assumed = ProjectContext.config.get_assumed_latest_completed_trading_date()
    is_truncated, hint, settings_path = _demo_truncation_meta()
    return {
        "assumed_latest_completed_trading_date": assumed,
        "effective_end_date": None,
        "is_end_date_truncated": is_truncated,
        "truncation_hint": hint,
        "truncation_settings_path": settings_path or None,
    }


def _resolve_freshness_end_date(data_manager) -> str:
    """计划和“是否还要更新”共用的截止数据日（日历；不按本地会员窗裁）。"""
    from core.modules.data_source.core.service.renew_progress import resolve_uptodate_day

    return resolve_uptodate_day(data_manager)


def get_data_end_meta(data_manager) -> Dict[str, Any]:
    """Summarize renew effective end date；assumed 仅作计算侧展示。"""
    assumed = ProjectContext.config.get_assumed_latest_completed_trading_date()
    effective_end = _resolve_freshness_end_date(data_manager)
    is_truncated, hint, settings_path = _demo_truncation_meta()

    return {
        "assumed_latest_completed_trading_date": assumed,
        "effective_end_date": effective_end or None,
        "is_end_date_truncated": is_truncated,
        "truncation_hint": hint,
        "truncation_settings_path": settings_path or None,
    }


def _build_freshness_context(
    *,
    source_key: str,
    config: DataSourceConfig,
    mappings: HandlerMapping,
    data_manager,
) -> Dict[str, Any]:
    latest = _resolve_freshness_end_date(data_manager)
    dependencies: Dict[str, Any] = {}
    for dep in mappings.get_depend_on_data_source_names(source_key):
        if dep == "latest_completed_trading_date":
            dependencies[dep] = latest
        elif dep == "stock_list":
            try:
                rows = _issue_rows(DATA_KEY.STOCK_LIST)
                dependencies[dep] = DataManager.sample_universe.slice_stock_list(
                    rows or []
                )
            except Exception:
                dependencies[dep] = []
        elif dep == "index_list":
            try:
                dependencies[dep] = _issue_rows(
                    DATA_KEY.INDEX_LIST,
                    runtime={"sync_from_config": False},
                )
            except Exception:
                dependencies[dep] = []
        elif dep == "sw_industry":
            try:
                dependencies[dep] = _issue_rows(DATA_KEY.SW_INDUSTRY_LIST) or []
            except Exception:
                dependencies[dep] = []

    return {
        "config": config,
        "data_manager": data_manager,
        "latest_completed_trading_date": latest,
        "dependencies": dependencies,
        # freshness 探针常缺实体列表；date_range 勿 warning 刷屏
        "purpose": "freshness",
    }


_STATUS_FALLBACKS: Dict[str, str] = {
    "needs_update": "需要更新",
    "up_to_date": "已经更新",
}


def _status_label(code: str) -> str:
    """Keep status codes stable; localize labels via Locale.t with zh fallback."""
    locale_key = f"data_source.status.{code}"
    try:
        from core.infra.locale import Locale
        from core.infra.locale.constants import missing_message_key

        text = Locale.t(locale_key)
        if text and text != missing_message_key(locale_key):
            return text
    except Exception:
        pass
    return _STATUS_FALLBACKS.get(code, code)


def updated_through(config: DataSourceConfig, data_manager) -> str:
    """这张源已经更新到的日期。多只股票时取最晚的那一个水位。"""
    if config is None or data_manager is None:
        return ""
    if not config.get_date_field():
        return ""
    from core.modules.data_source.core.service.date_range.date_range_service import DateRangeService

    try:
        recorded = DateRangeService().compute_last_update_map({
            "config": config,
            "data_manager": data_manager,
        })
    except Exception:
        return ""
    dates = [str(value).strip() for value in (recorded or {}).values() if str(value or "").strip()]
    return max(dates) if dates else ""


def evaluate_update_status(
    *,
    source_key: str,
    config: DataSourceConfig,
    mappings: HandlerMapping,
    data_manager,
) -> Tuple[str, str, str]:
    """
    Return ``(update_status, update_status_label, update_status_hint)``.

    Delegates to ``needs_renew_work``: last successful check versus the declared interval.
    Status codes stay ``needs_update`` / ``up_to_date``; labels follow Locale.t.
    """
    if not data_manager:
        return "needs_update", _status_label("needs_update"), ""

    try:
        context = _build_freshness_context(
            source_key=source_key,
            config=config,
            mappings=mappings,
            data_manager=data_manager,
        )
        if needs_renew_work(context, source_key=source_key):
            _, hint, _ = _demo_truncation_meta()
            return "needs_update", _status_label("needs_update"), hint
        return "up_to_date", _status_label("up_to_date"), ""
    except Exception:
        return "needs_update", _status_label("needs_update"), ""

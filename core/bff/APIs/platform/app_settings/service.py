"""App settings service — userspace database / data.json read-write (no Flask)."""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from core.infra.discovery import Discovery
from core.infra.project_context import ProjectContext
from core.infra.project_context.contracts import (
    DEFAULT_DUCKDB_DOMAINS,
    SUPPORTED_DB_TYPES,
)
from core.bff.APIs.platform.locale_text import t as _t
from core.bff.shared.file_ops import atomic_write_text

logger = logging.getLogger(__name__)

_DB_NAME_PATTERN = re.compile(r"^[A-Za-z0-9_\-.]+$")


def _database_config_dir() -> Path:
    return ProjectContext.path.get_user_config_root() / "database"


def _write_json(path: Path, data: dict) -> None:
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    atomic_write_text(path, text, encoding="utf-8")


def _read_flat_type_config(type_path: Path, database_type: str) -> dict:
    raw = Discovery.file.load_json(type_path) if type_path.exists() else {}
    if not isinstance(raw, dict):
        return {}
    inner = raw.get(database_type)
    if isinstance(inner, dict):
        return dict(inner)
    return dict(raw)


def _duckdb_domains_payload(cfg: Dict[str, Any]) -> Dict[str, str]:
    duck = cfg.get("duckdb") if isinstance(cfg.get("duckdb"), dict) else {}
    domains = duck.get("domains") if isinstance(duck.get("domains"), dict) else {}
    out: Dict[str, str] = {}
    for name, block in domains.items():
        if isinstance(block, dict) and block.get("db_path"):
            out[str(name)] = str(block["db_path"])
    return out


def database_settings_response(cfg: Dict[str, Any]) -> Dict[str, Any]:
    dt = str(cfg.get("database_type") or "duckdb").strip().lower()
    if dt == "duckdb":
        return {
            "database_type": dt,
            "database": "",
            "duckdb_domains": _duckdb_domains_payload(cfg),
        }
    inner = cfg.get(dt) if isinstance(cfg.get(dt), dict) else {}
    name = str(inner.get("database") or "").strip()
    return {"database_type": dt, "database": name, "duckdb_domains": {}}


def get_database_settings() -> Dict[str, Any]:
    cfg = ProjectContext.config.load_database_config()
    return database_settings_response(cfg)


def save_database_settings(payload: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Return ``(response_body, error_message)``."""
    dt = str(payload.get("database_type") or "").strip().lower()
    if dt not in SUPPORTED_DB_TYPES:
        return None, _t("bff.settings.database.type_invalid")

    base = _database_config_dir()
    base.mkdir(parents=True, exist_ok=True)

    common_path = base / "common.json"
    common: dict = {}
    if common_path.exists():
        loaded = Discovery.file.load_json(common_path)
        if isinstance(loaded, dict):
            common = dict(loaded)
    common["database_type"] = dt
    _write_json(common_path, common)
    logger.info("[bff.settings] wrote database_type=%s to %s", dt, common_path)

    if dt == "duckdb":
        type_path = base / "duckdb.json"
        if not type_path.is_file():
            _write_json(type_path, {"domains": dict(DEFAULT_DUCKDB_DOMAINS)})
            logger.info("[bff.settings] created default duckdb.json at %s", type_path)
        cfg = ProjectContext.config.load_database_config(dt)
        return database_settings_response(cfg), None

    db_name = str(payload.get("database") or "").strip()
    if not db_name:
        return None, _t("bff.settings.database.name_required")
    if len(db_name) > 128 or not _DB_NAME_PATTERN.match(db_name):
        return None, _t("bff.settings.database.name_invalid")

    type_path = base / f"{dt}.json"
    inner = _read_flat_type_config(type_path, dt)
    inner["database"] = db_name
    _write_json(type_path, inner)
    logger.info("[bff.settings] wrote database=%r for type=%s to %s", db_name, dt, type_path)
    return {"database_type": dt, "database": db_name, "duckdb_domains": {}}, None


def _get_assumed_latest_completed_trading_date() -> Optional[str]:
    data_config = ProjectContext.config.load_data_config()
    return data_config.get("assumed_latest_completed_trading_date")


def normalize_yyyymmdd(value: Any, field: str, *, required: bool = False) -> Optional[str]:
    if value is None:
        if required:
            raise ValueError(_t("bff.settings.field.required", field=field))
        return None
    raw = str(value).strip().replace("-", "")
    if not raw:
        if required:
            raise ValueError(_t("bff.settings.field.required", field=field))
        return None
    if len(raw) != 8 or not raw.isdigit():
        raise ValueError(_t("bff.settings.field.yyyymmdd", field=field))
    return raw


def normalize_positive_int(value: Any, field: str) -> int:
    if isinstance(value, bool):
        raise ValueError(_t("bff.settings.field.positive_int", field=field))
    try:
        n = int(value)
    except (TypeError, ValueError) as e:
        raise ValueError(_t("bff.settings.field.positive_int", field=field)) from e
    if n < 1:
        raise ValueError(_t("bff.settings.field.gt_zero", field=field))
    return n


def data_settings_response(cfg: Dict[str, Any]) -> Dict[str, Any]:
    # use_sample_stock_list 是开发后门，不进入设置 API；只由 CLI/手改 data.json 控制。
    sim_max: Optional[int] = None
    try:
        sim_max = int(ProjectContext.config.get_simulation_results_max_stale_envs())
    except Exception:
        raw = cfg.get("retention") if isinstance(cfg.get("retention"), dict) else {}
        try:
            sim_max = int(raw.get("simulation_results_max_stale_envs"))
        except (TypeError, ValueError):
            sim_max = None
        if sim_max is not None and sim_max < 1:
            sim_max = None
    return {
        "default_start_date": str(cfg.get("default_start_date") or "").strip(),
        "default_market_id": str(cfg.get("default_market_id") or "").strip(),
        "assumed_latest_completed_trading_date": _get_assumed_latest_completed_trading_date(),
        "simulation_results_max_stale_envs": sim_max,
        "config_path": str(ProjectContext.path.get_user_config_root() / "data.json"),
    }


def get_data_settings() -> Dict[str, Any]:
    cfg = ProjectContext.config.load_data_config()
    return data_settings_response(cfg)


def save_data_settings(payload: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    try:
        default_start = normalize_yyyymmdd(
            payload.get("default_start_date"),
            "default_start_date",
            required=True,
        )
        assumed = normalize_yyyymmdd(
            payload.get("assumed_latest_completed_trading_date"),
            "assumed_latest_completed_trading_date",
        )
        default_market_id = str(payload.get("default_market_id") or "").strip()
        if not default_market_id:
            raise ValueError(_t("bff.settings.data.market_required"))
        from core.modules.market_rules import MarketRules

        known = set(MarketRules.available_ids())
        if default_market_id not in known:
            raise ValueError(
                _t(
                    "bff.settings.data.market_unknown",
                    id=repr(default_market_id),
                    options=", ".join(sorted(known)),
                )
            )
        sim_max = None
        if "simulation_results_max_stale_envs" in payload:
            sim_max = normalize_positive_int(
                payload.get("simulation_results_max_stale_envs"),
                "simulation_results_max_stale_envs",
            )
    except ValueError as exc:
        return None, str(exc)

    path = ProjectContext.path.get_user_config_root() / "data.json"
    path.parent.mkdir(parents=True, exist_ok=True)

    existing: dict = {}
    if path.exists():
        loaded = Discovery.file.load_json(path)
        if isinstance(loaded, dict):
            existing = dict(loaded)

    existing["default_start_date"] = default_start
    existing["default_market_id"] = default_market_id
    existing["assumed_latest_completed_trading_date"] = assumed
    # 不读写 use_sample_stock_list：设置页保存不得写入/清空该开发配置。
    if sim_max is not None:
        retention = existing.get("retention")
        retention = dict(retention) if isinstance(retention, dict) else {}
        retention["simulation_results_max_stale_envs"] = sim_max
        existing["retention"] = retention
    _write_json(path, existing)
    logger.info("[bff.settings] wrote data settings to %s", path)

    cfg = ProjectContext.config.load_data_config()
    return data_settings_response(cfg), None


def run_cache_clear(payload: Dict[str, Any]) -> Dict[str, Any]:
    def _flag(key: str) -> bool:
        return bool(payload.get(key))

    from core.modules.cli import Cli

    return Cli.dev.run_temp_cleanup(
        clear_backtest_results=_flag("clear_backtest_results"),
        clear_scan_results=_flag("clear_scan_results"),
        clear_userspace_ntq=_flag("clear_userspace_ntq"),
        clear_static_packages=_flag("clear_static_packages"),
    )


def get_trace_settings() -> Dict[str, Any]:
    """Current usage-telemetry consent state (``Trace.consent``)."""
    from core.infra.trace import Trace

    raw = Trace.consent.read()
    return {
        "decided": bool(raw.get("decided")),
        "enabled": bool(raw.get("enabled")),
        "needs_ask": bool(Trace.consent.needs_ask()),
        "decided_at": str(raw.get("decided_at") or ""),
        "source": str(raw.get("source") or ""),
    }


def save_trace_settings(payload: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """Persist consent via ``Trace.consent.set``; return ``(body, error)``."""
    if "enabled" not in payload:
        return None, _t("bff.settings.trace.enabled_required")
    enabled = payload.get("enabled")
    if not isinstance(enabled, bool):
        return None, _t("bff.settings.trace.enabled_bool")

    from core.infra.trace import Trace

    source = str(payload.get("source") or "settings_ui").strip()[:32] or "settings_ui"
    ok_set = Trace.consent.set(enabled, source=source)
    if not ok_set:
        return None, _t("bff.settings.trace.save_failed")
    return get_trace_settings(), None


def get_membership_settings() -> Dict[str, Any]:
    """通用凭证是否已装载。不返回明文。官网根地址只在 userspace 配置里改。"""
    from core.infra.membership import Membership

    status = dict(Membership.status())
    # 官网会员面（顶栏 / 设置「会员」）跟 ntq_external 同开同关；本地凭证文件仍可保留。
    try:
        from userspace.modules.ntq_external.gate import is_enabled as ntq_enabled

        status["ntq_external_enabled"] = bool(ntq_enabled())
    except Exception:
        status["ntq_external_enabled"] = False
    return status


def save_membership_settings(payload: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """把官网通用凭证写入 userspace。"""
    token = payload.get("token") if isinstance(payload, dict) else None
    if not isinstance(token, str) or not token.strip():
        return None, _t("bff.settings.membership.token_required")
    from core.infra.membership import Membership

    err = Membership.save(token)
    if err:
        return None, err
    try:
        from core.infra.trace import Trace

        Trace.track_member_bind(source="membership_save", force=True)
    except Exception:
        pass
    return Membership.status(), None


def clear_membership_settings() -> Dict[str, Any]:
    """删除 userspace 里的通用凭证文件。"""
    from core.infra.membership import Membership

    Membership.clear()
    return Membership.status()


def _feedback_facade():
    """官网反馈门面；未启用 / 无 ``ntq_external`` 时返回 None（本机仍可用）。"""
    try:
        from userspace.modules.ntq_external.gate import is_enabled as ntq_enabled

        if not ntq_enabled():
            return None
        from userspace.modules.ntq_external.feedback import Feedback

        return Feedback
    except ImportError:
        return None


def get_feedback_settings() -> Dict[str, Any]:
    """Soft-prompt prefs (independent of Trace.consent)."""
    Feedback = _feedback_facade()
    if Feedback is None:
        return {
            "prompts_disabled": True,
            "decided_at": "",
            "source": "",
            "contact_url": "",
        }
    prefs = Feedback.get_prefs()
    return {
        "prompts_disabled": bool(prefs.get("prompts_disabled")),
        "decided_at": str(prefs.get("decided_at") or ""),
        "source": str(prefs.get("source") or ""),
        "contact_url": Feedback.contact_url(),
    }


def save_feedback_settings(payload: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    if "prompts_disabled" not in payload:
        return None, _t("bff.settings.feedback.prompts_disabled_required")
    disabled = payload.get("prompts_disabled")
    if not isinstance(disabled, bool):
        return None, _t("bff.settings.feedback.prompts_disabled_bool")

    Feedback = _feedback_facade()
    if Feedback is None:
        return None, _t("bff.settings.feedback.unavailable")
    source = str(payload.get("source") or "settings_ui").strip()[:32] or "settings_ui"
    ok_set = Feedback.set_prompts_disabled(disabled, source=source)
    if not ok_set:
        return None, _t("bff.settings.feedback.save_failed")
    return get_feedback_settings(), None


def note_feedback_task_success(payload: Dict[str, Any]) -> Dict[str, Any]:
    Feedback = _feedback_facade()
    if Feedback is None:
        return {"should_prompt": False}
    source = str((payload or {}).get("source") or "").strip()[:32]
    return Feedback.note_task_success(source=source)


def submit_feedback(payload: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    rating = str((payload or {}).get("rating") or "").strip().lower()
    if rating not in {"up", "down"}:
        return None, _t("bff.settings.feedback.rating_invalid")

    Feedback = _feedback_facade()
    if Feedback is None:
        return None, _t("bff.settings.feedback.unavailable")
    text = str((payload or {}).get("text") or "")
    source = str((payload or {}).get("source") or "popup").strip()[:32] or "popup"
    ok_send = Feedback.submit(rating=rating, text=text, source=source)
    if not ok_send:
        return None, _t("bff.settings.feedback.submit_failed")
    return {"status": "ok"}, None


def feedback_prompt_action(payload: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    action = str((payload or {}).get("action") or "").strip().lower()
    Feedback = _feedback_facade()
    if Feedback is None:
        return None, _t("bff.settings.feedback.unavailable")

    if action == "snooze":
        Feedback.snooze_prompt()
        return {"status": "ok", "action": "snooze"}, None
    if action == "disable":
        source = str((payload or {}).get("source") or "popup").strip()[:32] or "popup"
        ok_set = Feedback.disable_prompts(source=source)
        if not ok_set:
            return None, _t("bff.settings.feedback.disable_failed")
        return {"status": "ok", "action": "disable"}, None
    return None, _t("bff.settings.feedback.action_invalid")


def get_ui_helper() -> Dict[str, Any]:
    """Global helper 关闭账本（``ui_helper.json``）。"""
    from .ui_helper import get_ui_helper as _get

    return _get()


def save_ui_helper(payload: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """关闭一份 global helper。未知 helpId 仍写入。"""
    from .ui_helper import save_ui_helper as _save

    if not isinstance(payload, dict):
        return None, _t("bff.platform.body_must_be_object")
    return _save(payload)

"""扫描日锚点与当日有 K 线的股票宇宙。

本文件:
- ScanDateResolver: anchor_date、scan_date + stock_ids、K 线最新日
  边界: 日历推算仍经 DataManager.calendar；K 线元数据经 ``kline_contract``；
        不负责 BE 扫描或 CSV 缓存写盘
"""

from __future__ import annotations

import logging
import math
from typing import Any, Dict, List, Optional, Tuple

from core.modules.strategy.core.helpers.kline_contract import (
    load_kline_latest_date as _contract_kline_latest_date,
    stock_ids_with_kline_on,
)

logger = logging.getLogger(__name__)

# 当天有行情的股票数至少要达到上一开市日的这个比例，才算对齐。
_STRICT_COVERAGE = 0.8
NO_DAILY_KLINE = "无法扫描：本地没有日 K 线。"


def display_calendar_date(value: str) -> str:
    """用户可见日历日：YYYYMMDD → YYYY-MM-DD；空则 —。"""
    raw = str(value or "").strip()
    if not raw:
        return "—"
    try:
        from core.infra.utils import Utils

        formatted = Utils.date.to_format(raw, Utils.date.FMT_YYYY_MM_DD)
        if formatted:
            return formatted
    except Exception:
        pass
    if len(raw) == 8 and raw.isdigit():
        return f"{raw[:4]}-{raw[4:6]}-{raw[6:]}"
    return raw


class ScanDateResolver:
    """解析 scan_date + universe（当日有日 K 的股票）。"""

    def __init__(self, data_manager: Any) -> None:
        self.data_manager = data_manager

    @staticmethod
    def load_kline_latest_date(data_manager: Any = None) -> str:
        _ = data_manager
        return _contract_kline_latest_date("daily")

    @staticmethod
    def resolve_anchor_date(data_manager: Any, *, use_strict: bool) -> str:
        """严格：real-world 上一完整交易日；非严格：freshness 截至日（并 clamp 到 K 线最新）。"""
        meta = ScanDateResolver.resolve_anchor_meta(data_manager, use_strict=use_strict)
        return str(meta.get("scan_date") or "").strip()

    @staticmethod
    def resolve_anchor_meta(data_manager: Any, *, use_strict: bool) -> Dict[str, Any]:
        """解析扫描锚点，并返回来源说明（供报告 / CLI 标注）。"""
        cal_svc = getattr(getattr(data_manager, "service", None), "calendar", None)
        kline_latest = ScanDateResolver.load_kline_latest_date(data_manager)

        assumed_latest = ""
        try:
            from core.infra.project_context import ProjectContext

            assumed_latest = str(
                ProjectContext.config.get_assumed_latest_completed_trading_date() or ""
            ).strip()
        except Exception:
            assumed_latest = ""

        raw_anchor = ""
        source = ""
        source_detail = ""

        if cal_svc is None:
            return ScanDateResolver._finalize_meta(
                scan_date="",
                use_strict=use_strict,
                raw_anchor="",
                kline_latest=kline_latest,
                assumed_latest=assumed_latest,
                source="unavailable",
                source_detail="calendar service 不可用，无法解析扫描日",
            )

        try:
            if use_strict:
                from core.modules.data_source import DataSourceManager

                DataSourceManager.ensure_calendar_real_world_fetcher_registered()
                raw_anchor = str(
                    cal_svc.get_real_world_latest_completed_trading_date() or ""
                ).strip()
                source = "real_world_latest_completed"
                source_detail = (
                    "严格模式：取真实世界上一完整交易日"
                    f"（→ {display_calendar_date(raw_anchor) if raw_anchor else '空'}）"
                )
            else:
                if assumed_latest:
                    raw_anchor = _contract_kline_latest_date("daily", as_of=assumed_latest)
                    source = "data_json_assumed_latest"
                    source_detail = (
                        "演示模式：不超过假定截止日 "
                        f"{display_calendar_date(assumed_latest)}，"
                        "用最后完整数据日 "
                        f"{display_calendar_date(raw_anchor) if raw_anchor else '空'}"
                    )
                else:
                    raw_anchor = kline_latest
                    source = "kline_latest"
                    source_detail = (
                        "演示模式：没有假定截止日，用最后有行情的交易日 "
                        f"{display_calendar_date(raw_anchor) if raw_anchor else '空'}"
                    )
        except Exception as exc:
            logger.debug("resolve_anchor_meta failed use_strict=%s: %s", use_strict, exc)
            return ScanDateResolver._finalize_meta(
                scan_date="",
                use_strict=use_strict,
                raw_anchor="",
                kline_latest=kline_latest,
                assumed_latest=assumed_latest,
                source="error",
                source_detail=f"解析扫描锚点失败: {exc}",
            )

        return ScanDateResolver._finalize_meta(
            scan_date=raw_anchor,
            use_strict=use_strict,
            raw_anchor=raw_anchor,
            kline_latest=kline_latest,
            assumed_latest=assumed_latest,
            source=source,
            source_detail=source_detail,
        )

    @staticmethod
    def _finalize_meta(
        *,
        scan_date: str,
        use_strict: bool,
        raw_anchor: str,
        kline_latest: str,
        assumed_latest: str,
        source: str,
        source_detail: str,
    ) -> Dict[str, Any]:
        day = str(scan_date or "").strip()
        clamped = False
        # 演示：锚点仍晚于库内 K 线时截到最后有行情的一天，且不超过假定截止日。
        # 严格：禁止截断——真实交易日无本地数据时由上层硬失败。
        if (
            (not use_strict)
            and day
            and kline_latest
            and day > kline_latest
            and not assumed_latest
        ):
            logger.warning(
                "扫描锚点 %s 晚于库内 K 线最新日 %s，按 %s 执行扫描",
                day,
                kline_latest,
                kline_latest,
            )
            day = kline_latest
            clamped = True
            source_detail = (
                f"{source_detail}；锚点晚于库内 K 线最新日 {display_calendar_date(kline_latest)}，已截断到该日"
            )
            source = f"{source}+kline_clamp"

        mode = "strict" if use_strict else "non_strict"
        return {
            "scan_date": day,
            "use_strict": bool(use_strict),
            "mode": mode,
            "mode_label": "严格模式" if use_strict else "非严格模式",
            "raw_anchor": str(raw_anchor or "").strip(),
            "kline_latest": str(kline_latest or "").strip(),
            "assumed_latest_completed_trading_date": str(assumed_latest or "").strip(),
            "clamped_to_kline": clamped,
            "source": source,
            "source_detail": source_detail,
        }

    @staticmethod
    def strict_data_block_reason(
        data_manager: Any,
        *,
        meta: Optional[Dict[str, Any]] = None,
    ) -> str:
        """严格模式数据门禁。满足返回空串。不看身份。

        三件事都要成立：真实世界上一完整交易日能解析；本地交易日历覆盖这一天；
        这一天有行情的股票数接近上一开市日。只更新少数股票不算对齐。
        """
        resolved = meta if isinstance(meta, dict) else None
        if resolved is None:
            resolved = ScanDateResolver.resolve_anchor_meta(
                data_manager, use_strict=True
            )
        raw = str(resolved.get("raw_anchor") or resolved.get("scan_date") or "").strip()
        kline_latest = str(
            resolved.get("kline_latest")
            or ScanDateResolver.load_kline_latest_date(data_manager)
            or ""
        ).strip()
        if not raw:
            detail = str(resolved.get("source_detail") or "").strip()
            suffix = f"（{detail}）" if detail else ""
            return (
                "严格模式：无法解析真实世界最新已完成交易日"
                f"{suffix}。请检查日历或网络后重试，或改用「扫描演示」。"
            )
        cal = getattr(getattr(data_manager, "service", None), "calendar", None)
        if cal is None:
            return "严格模式：本地交易日历不可用。请检查日历后重试，或改用「扫描演示」。"
        try:
            covered = str(cal.get_db_latest_trading_date() or "").strip()
            opens = list(cal.load_open_dates(raw, raw) or [])
            prev = str(cal.previous_open_date(raw) or "").strip()
        except Exception as exc:
            logger.debug("strict calendar check failed: %s", exc)
            return "严格模式：读取本地交易日历失败。请检查日历后重试，或改用「扫描演示」。"
        day = display_calendar_date(raw)
        if not covered or covered < raw:
            return (
                f"严格模式：本地交易日历没有覆盖 {day}。"
                "请先更新交易日历，或改用「扫描演示」。"
            )
        if raw not in {str(item).strip() for item in opens}:
            return (
                f"严格模式：本地交易日历里 {day} 不是开市日。"
                "请先更新交易日历，或改用「扫描演示」。"
            )
        today_ids = ScanDateResolver(data_manager).stocks_with_kline(raw)
        if not today_ids:
            latest_bit = (
                f"（库内日 K 最新到 {display_calendar_date(kline_latest)}）"
                if kline_latest
                else ""
            )
            return (
                f"严格模式：交易日 {day} 没有股票行情{latest_bit}。"
                "请先更新全部行情，或改用「扫描演示」。"
            )
        if prev:
            prev_ids = ScanDateResolver(data_manager).stocks_with_kline(prev)
            if prev_ids:
                need = max(1, math.ceil(len(prev_ids) * _STRICT_COVERAGE))
                if len(today_ids) < need:
                    return (
                        f"严格模式：交易日 {day} 只有 {len(today_ids)} 只股票有行情，"
                        f"上一交易日 {display_calendar_date(prev)} 有 {len(prev_ids)} 只。"
                        "更新少数股票不算对齐。请更新全部行情，或改用「扫描演示」。"
                    )
        return ""


    def resolve_scan_date(self, *, use_strict: bool) -> Tuple[str, List[str]]:
        day, ids, _meta = self.resolve_scan_date_with_meta(use_strict=use_strict)
        return day, ids

    def resolve_scan_date_with_meta(
        self, *, use_strict: bool
    ) -> Tuple[str, List[str], Dict[str, Any]]:
        meta = self.resolve_anchor_meta(self.data_manager, use_strict=use_strict)
        scan_date = str(meta.get("scan_date") or "").strip()
        if not scan_date:
            raise ValueError(
                "failed to resolve scan date "
                f"({'strict/real-world' if use_strict else 'non-strict/freshness'})"
            )
        stock_ids = self.stocks_with_kline(scan_date)
        if not stock_ids:
            raise ValueError(f"no kline data on {scan_date}")
        return scan_date, stock_ids, meta

    def stocks_with_kline(self, date: str) -> List[str]:
        return stock_ids_with_kline_on(date, term="daily")


__all__ = ["ScanDateResolver", "display_calendar_date"]

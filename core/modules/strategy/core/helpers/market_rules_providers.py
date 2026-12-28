"""把已 load 的 contract 快照装进 MarketRules 的 lot / period provider。

MarketRules 只声明 ``data_key`` 与判定方式；数据来自一次 load 的
``stock.list`` / ``trade.calendar`` / ``stock.halt_periods``。

两个入口：
- ``install_market_rules_providers_from_loaded``：enum 等 bundle 执行器，
  用 JobBundleLoader 已载入的 global / entity contract。
- ``install_market_rules_providers_standalone``：price_factor 等无 bundle
  执行器，按挂载市场声明自行一次 load。
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Mapping, Optional, Sequence

from core.modules.data_contract import ContractIssuer
from core.modules.data_contract.contracts import DATA_KEY
from core.modules.market_rules import MarketRules
from core.modules.market_rules.core.lot_field_provider import build_lot_field_provider
from core.modules.market_rules.core.period_provider import build_period_provider

logger = logging.getLogger(__name__)


def _norm_ymd(raw: Any) -> str:
    day = str(raw or "").strip().replace("-", "").replace("/", "")
    if len(day) != 8 or not day.isdigit():
        return ""
    return day


def list_date_index(stock_list: Sequence[Any]) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for row in stock_list or []:
        if not isinstance(row, Mapping):
            continue
        sid = str(row.get("id") or "").strip()
        if not sid:
            continue
        ld = _norm_ymd(row.get("list_date"))
        if ld:
            out[sid] = ld
    return out


def open_dates_from_calendar(calendar_rows: Sequence[Any]) -> List[str]:
    dates = []
    for row in calendar_rows or []:
        if not isinstance(row, Mapping):
            continue
        day = _norm_ymd(row.get("date") or row.get("cal_date"))
        if day:
            dates.append(day)
    return sorted(set(dates))


def _lot_field_name() -> str:
    try:
        maps = MarketRules.current().raw_settings.get("instrument_maps")
        lot_map = maps.get("lot") if isinstance(maps, dict) else {}
        if isinstance(lot_map, dict):
            return str(lot_map.get("field") or "board_lot").strip() or "board_lot"
    except RuntimeError:
        pass
    return "board_lot"


def _install(
    *,
    stock_list: Sequence[Any],
    calendar_rows: Sequence[Any],
    halt_rows_by_stock: Optional[Mapping[str, Sequence[Any]]] = None,
    halt_checker=None,
) -> None:
    MarketRules.set_lot_field_provider(
        build_lot_field_provider(stock_list, default_field=_lot_field_name())
    )
    MarketRules.set_period_provider(
        build_period_provider(
            list_date_by_stock=list_date_index(stock_list),
            open_dates=open_dates_from_calendar(calendar_rows),
            halt_rows_by_stock=halt_rows_by_stock or {},
            halt_checker=halt_checker,
        )
    )


def install_market_rules_providers_from_loaded(
    *,
    global_data: Optional[Mapping[str, Any]] = None,
    entity_contracts: Optional[Mapping[str, Any]] = None,
) -> None:
    """用当前 job 已载入的 global / entity contract 注入 lot + period provider。"""
    globals_map = dict(global_data or {})
    contracts = dict(entity_contracts or {})

    halt = contracts.get(DATA_KEY.STOCK_HALT_PERIODS)
    halt_checker = None
    halt_rows: Dict[str, List[Any]] = {}
    if halt is not None and callable(getattr(halt, "is_halted_on", None)):
        halt_checker = halt.is_halted_on
    elif halt is not None and callable(getattr(halt, "periods_for", None)):
        for sid in list_date_index(globals_map.get(DATA_KEY.STOCK_LIST) or []):
            halt_rows[sid] = list(halt.periods_for(sid) or [])

    _install(
        stock_list=list(globals_map.get(DATA_KEY.STOCK_LIST) or []),
        calendar_rows=list(globals_map.get(DATA_KEY.TRADE_CALENDAR) or []),
        halt_rows_by_stock=halt_rows,
        halt_checker=halt_checker,
    )


def install_market_rules_providers_standalone(
    *,
    entity_ids: Sequence[str] = (),
    start: str = "",
    end: str = "",
) -> None:
    """无 bundle 的执行器：按挂载市场声明一次 load 后注入。

    需要什么由 ``MarketRuleset.auto_inject_contract_keys``（risk_tags 推导）
    决定；未 mount 或无声明时不装。stock.list / trade.calendar 顺带满足
    lot 与 IPO 窗。
    """
    try:
        rules = MarketRules.current()
    except RuntimeError:
        return

    stock_list: List[Any] = []
    calendar_rows: List[Any] = []
    halt_rows: Dict[str, List[Any]] = {}
    try:
        stock_list = list(
            ContractIssuer.issue(DATA_KEY.STOCK_LIST, fill_in_data=True).get_data() or []
        )
    except Exception as exc:
        logger.warning("stock.list 加载失败，lot/IPO 窗判不到：%s", exc)
    if str(start or "").strip() and str(end or "").strip():
        try:
            calendar_rows = list(
                ContractIssuer.issue(
                    DATA_KEY.TRADE_CALENDAR,
                    runtime={"start": str(start).strip(), "end": str(end).strip()},
                    fill_in_data=True,
                ).get_data()
                or []
            )
        except Exception as exc:
            logger.warning("trade.calendar 加载失败，IPO 窗判不到：%s", exc)
    ids = [str(x).strip() for x in entity_ids if str(x).strip()]
    if DATA_KEY.STOCK_HALT_PERIODS in rules.auto_inject_contract_keys() and ids:
        try:
            halt_contract = ContractIssuer.issue(
                DATA_KEY.STOCK_HALT_PERIODS, fill_in_data=False
            )
            halt_rows = {
                str(sid): list(rows or [])
                for sid, rows in dict(
                    halt_contract.load_batch(
                        ids, {"start": str(start).strip(), "end": str(end).strip()}
                    )
                    or {}
                ).items()
            }
        except Exception as exc:
            logger.warning("stock.halt_periods 加载失败，is_tradable 将看不到停牌：%s", exc)
    _install(
        stock_list=stock_list,
        calendar_rows=calendar_rows,
        halt_rows_by_stock=halt_rows,
    )


__all__ = [
    "install_market_rules_providers_from_loaded",
    "install_market_rules_providers_standalone",
    "list_date_index",
    "open_dates_from_calendar",
]
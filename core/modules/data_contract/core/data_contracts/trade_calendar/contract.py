"""TradeCalendar Contract — 直读 ``sys_data_trade_calendar`` 开市日。"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Mapping, Optional, Sequence

from core.modules.data_contract.core.base.base_key_contract import BaseContract
from core.modules.data_contract.core.data_contracts._table_io import system_table
from core.modules.data_manager.base_tables import BaseTableNames

logger = logging.getLogger(__name__)


class TradeCalendarContract(BaseContract):
    """交易日历 Contract（开市日 → ``date`` / ``is_open`` 契约行）。"""

    def load(
        self,
        params: Mapping[str, Any],
        context: Optional[Mapping[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        start = params.get("start")
        end = params.get("end")
        if not start or not end:
            raise ValueError("trade.calendar loader params 须含 start、end（YYYYMMDD）")
        market = str(params.get("market") or "").strip()
        if not market:
            from core.modules.market_rules import MarketRules

            market = MarketRules.resolve_calendar_market_id()
        period_start = str(start).strip()
        period_end = str(end).strip()

        try:
            model = system_table(BaseTableNames.TRADE_CALENDAR.value)
            if not model:
                return []
            rows = model.load_range(
                period_start,
                period_end,
                market=market,
                is_open=1,
            )
            result = [
                {"date": str((row or {}).get("cal_date") or "").strip(), "is_open": True}
                for row in (rows or [])
                if str((row or {}).get("cal_date") or "").strip()
            ]
            logger.info(
                "TradeCalendarContract.load() 成功：start=%s, end=%s, 数据量=%s",
                start,
                end,
                len(result),
            )
            return result
        except Exception as e:
            logger.error(
                "TradeCalendarContract.load() 失败：start=%s, end=%s, error=%s",
                start,
                end,
                e,
                exc_info=True,
            )
            return []

    def load_batch(
        self,
        entity_ids: Sequence[str],
        params: Mapping[str, Any],
        context: Optional[Mapping[str, Any]] = None,
    ) -> Mapping[str, Any]:
        data = self.load(params, context)
        return {str(eid).strip(): data for eid in entity_ids if str(eid).strip()}

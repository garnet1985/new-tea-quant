"""StockIntradayKlineIssued — bar_time 轴上的 until。"""

from __future__ import annotations

from typing import Optional

from core.modules.data_contract.core.base.base_time_series_contract import (
    BaseTimeSeriesContract,
)


class StockIntradayKlineIssued(BaseTimeSeriesContract):
    """亚日 K：``base_time_field=bar_time``；``normalize_as_of`` 保留到分钟。"""

    def get_base_time_field(self) -> Optional[str]:
        if self.runtime.base_time_field:
            return self.runtime.base_time_field
        if self.meta.base_time_field:
            return self.meta.base_time_field
        return "bar_time"

    def normalize_as_of(self, as_of: str) -> str:
        digits = "".join(ch for ch in str(as_of or "") if ch.isdigit())
        if len(digits) >= 12:
            return digits[:12]
        if len(digits) == 8:
            # 仅日：until 含当日全部 bar
            return digits + "2359"
        return digits or str(as_of or "").strip()


__all__ = ["StockIntradayKlineIssued"]

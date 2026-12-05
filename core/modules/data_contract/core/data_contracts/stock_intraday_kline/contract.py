"""Stock intraday K-line Contract — ``sys_data_stock_intraday_klines``。

演示默认 ``term=1h``；表可为空。出口贴 identity ``raw`` / ``hfq``（``adj_factor=1``），
与日 K 同行形，供 SafeBarValue / price 层统一取价。
"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Sequence

from core.modules.data_contract.core.base.base_key_contract import BaseContract
from core.modules.data_contract.core.data_contracts._kline_qfq_io import (
    attach_hfq_and_factor,
    snapshot_raw_prices,
)
from core.modules.data_contract.core.data_contracts._table_io import system_table
from core.modules.data_manager.base_tables import BaseTableNames

_DEFAULT_TERM = "1h"


def _norm_bar_bound(value: Any, *, end: bool = False) -> str:
    """窗界：12 位戳原样；8 位日 → 当日 0000 / 2359。"""
    digits = "".join(ch for ch in str(value or "") if ch.isdigit())
    if len(digits) >= 12:
        return digits[:12]
    if len(digits) == 8:
        return digits + ("2359" if end else "0000")
    return ""


def _attach_identity_adj(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """未复权表 → 与日 K 同形的 raw/hfq（factor=1）。"""
    out: List[Dict[str, Any]] = []
    for row in rows:
        bar = dict(row)
        snapshot_raw_prices(bar)
        attach_hfq_and_factor(bar, 1.0)
        out.append(bar)
    return out


class StockIntradayKlineContract(BaseContract):
    """亚日 K 线演示（默认 1h）；params 含 entity_id，可选 start/end/term。"""

    @staticmethod
    def _model() -> Any:
        return system_table(BaseTableNames.STOCK_INTRADAY_KLINES.value)

    @classmethod
    def _load_range(
        cls,
        stock_id: str,
        *,
        term: str,
        start: Optional[str],
        end: Optional[str],
    ) -> List[Dict[str, Any]]:
        model = cls._model()
        raw_rows = list(
            model.load_range(
                str(stock_id).strip(),
                term=term,
                start=start,
                end=end,
            )
            or []
        )
        return _attach_identity_adj(raw_rows)

    def load(self, params: Mapping[str, Any]) -> List[Dict[str, Any]]:
        entity_id = (
            params.get("entity_id")
            or params.get("stock_id")
            or params.get("id")
        )
        if entity_id is None or not str(entity_id).strip():
            raise ValueError("加载 stock.kline.1h 失败：缺少 entity_id")
        term = str(params.get("term") or _DEFAULT_TERM).strip() or _DEFAULT_TERM
        start = _norm_bar_bound(params.get("start"), end=False) or None
        end = _norm_bar_bound(params.get("end"), end=True) or None
        return self._load_range(
            str(entity_id).strip(), term=term, start=start, end=end
        )

    def load_batch(
        self,
        entity_ids: Sequence[str],
        params: Mapping[str, Any],
    ) -> Mapping[str, List[Dict[str, Any]]]:
        ids = [str(x).strip() for x in entity_ids if str(x).strip()]
        if not ids:
            return {}
        term = str(params.get("term") or _DEFAULT_TERM).strip() or _DEFAULT_TERM
        start = _norm_bar_bound(params.get("start"), end=False) or None
        end = _norm_bar_bound(params.get("end"), end=True) or None
        out: Dict[str, List[Dict[str, Any]]] = {}
        for sid in ids:
            out[sid] = self._load_range(sid, term=term, start=start, end=end)
        return out


__all__ = ["StockIntradayKlineContract"]

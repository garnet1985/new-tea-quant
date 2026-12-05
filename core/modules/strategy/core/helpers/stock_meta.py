"""股票元数据加载工具。

本文件:
- StockMetaHelper: 单股 / 批量 meta 加载
  边界: 经 ContractIssuer 读 ``stock.list`` / ``stock.sw_industry``；
        不经 ``DataManager.stock.list``；不负责 sampling

slice_based 在 reader ProcessPool 阶段会释放主进程 DuckDB。
此时禁止再开主库（会 wait/抢锁，Windows 上表现为卡死或 Conflicting lock）。
批量 meta 须在进池前写入 payload.stock_info。
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence

from core.modules.data_contract import ContractIssuer
from core.modules.data_contract.contracts import DATA_KEY
from core.modules.data_manager.contracts import normalize_delist_date

logger = logging.getLogger(__name__)


def _row_to_meta(
    sid: str,
    row: Mapping[str, Any],
    *,
    industry: str = "",
) -> Dict[str, Any]:
    delist = normalize_delist_date(
        row.get("delist_date") or row.get("delisted_date")
    )
    return {
        "id": sid,
        "name": row.get("name") or sid,
        "industry": industry or "",
        "type": row.get("type") or "",
        "exchange_center": row.get("exchange_center") or "",
        "delist_date": delist or "",
        "list_status": row.get("list_status") or "",
        "list_date": row.get("list_date") or "",
    }


def _load_list_rows(*, stock_id: Optional[str] = None) -> List[Dict[str, Any]]:
    runtime: Dict[str, Any] = {}
    if stock_id is not None and str(stock_id).strip():
        runtime["stock_id"] = str(stock_id).strip()
    contract = ContractIssuer.issue(
        DATA_KEY.STOCK_LIST,
        runtime=runtime or None,
        fill_in_data=True,
    )
    data = contract.get_data() if contract.is_loaded else None
    if isinstance(data, list):
        return [r for r in data if isinstance(r, Mapping)]
    return []


def _industry_l1_map(stock_ids: Sequence[str]) -> Dict[str, str]:
    ids = [str(s).strip() for s in stock_ids if str(s).strip()]
    if not ids:
        return {}
    try:
        contract = ContractIssuer.issue(
            DATA_KEY.STOCK_SW_INDUSTRY,
            entity_ids=ids,
            fill_in_data=True,
        )
        data = contract.get_data() if contract.is_loaded else None
    except Exception as exc:
        logger.warning("加载 stock.sw_industry 失败: n=%s error=%s", len(ids), exc)
        return {}
    if not isinstance(data, Mapping):
        return {}
    out: Dict[str, str] = {}
    for sid in ids:
        rows = data.get(sid) or []
        if not isinstance(rows, list) or not rows:
            continue
        first = rows[0]
        if isinstance(first, Mapping):
            out[sid] = str(first.get("l1_name") or "")
    return out


class StockMetaHelper:
    """加载单股 / 批量 meta（entity / slice 共用）。"""

    @staticmethod
    def fallback(stock_id: str) -> Dict[str, Any]:
        sid = str(stock_id or "").strip()
        return {
            "id": sid,
            "name": sid,
            "industry": "",
            "type": "",
            "exchange_center": "",
            "delist_date": "",
        }

    @staticmethod
    def load(stock_id: str) -> Dict[str, Any]:
        sid = str(stock_id or "").strip()
        fallback = StockMetaHelper.fallback(sid)
        if not sid:
            return fallback
        if StockMetaHelper._duckdb_pool_suspended():
            return fallback
        try:
            rows = _load_list_rows(stock_id=sid)
            if not rows:
                return fallback
            industry = _industry_l1_map([sid]).get(sid, "")
            return {**fallback, **_row_to_meta(sid, rows[0], industry=industry)}
        except Exception as exc:
            if sid.upper() != "DUMMY":
                logger.warning("加载股票元数据失败: stock_id=%s error=%s", sid, exc)
        return fallback

    @staticmethod
    def load_map(stock_ids: Iterable[str]) -> Dict[str, Dict[str, Any]]:
        """一次 ``stock.list`` 填充 meta；进程池 suspend 期间只返回 fallback。"""
        ids = [str(s).strip() for s in stock_ids if str(s).strip()]
        out = {sid: StockMetaHelper.fallback(sid) for sid in ids}
        if not ids:
            return out
        if StockMetaHelper._duckdb_pool_suspended():
            logger.warning(
                "DuckDB ProcessPool 已释放主库，跳过 stock meta 批量加载（%d ids）",
                len(ids),
            )
            return out
        try:
            rows = _load_list_rows()
            industry_names = _industry_l1_map(ids)
        except Exception as exc:
            logger.warning("批量加载股票元数据失败: error=%s", exc)
            return out

        by_id: Dict[str, Mapping[str, Any]] = {}
        for row in rows:
            rid = str(row.get("id") or "").strip()
            if rid:
                by_id[rid] = row
        for sid in ids:
            row = by_id.get(sid)
            if not row:
                continue
            out[sid] = _row_to_meta(
                sid, row, industry=industry_names.get(sid, "")
            )
        return out

    @staticmethod
    def from_payload(
        payload: Optional[Mapping[str, Any]],
        stock_ids: Iterable[str],
    ) -> Dict[str, Dict[str, Any]]:
        """优先用 payload.stock_info；缺省再 load_map（须主库仍可用）。"""
        ids = [str(s).strip() for s in stock_ids if str(s).strip()]
        cached = payload.get("stock_info") if isinstance(payload, Mapping) else None
        if isinstance(cached, dict) and cached:
            out: Dict[str, Dict[str, Any]] = {}
            for sid in ids:
                raw = cached.get(sid)
                if isinstance(raw, dict) and (
                    raw.get("id") or raw.get("name") is not None
                ):
                    out[sid] = {**StockMetaHelper.fallback(sid), **raw}
                    out[sid]["id"] = sid
                else:
                    out[sid] = StockMetaHelper.fallback(sid)
            return out
        return StockMetaHelper.load_map(ids)

    @staticmethod
    def _duckdb_pool_suspended() -> bool:
        try:
            from core.infra.db import Db

            return bool(Db.duckdb.worker_pool.is_main_active())
        except Exception:
            return False


__all__ = ["StockMetaHelper"]

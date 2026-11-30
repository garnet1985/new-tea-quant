"""
股票列表服务（ListService）

固定 API：
- load_single / load_meta：单股
- load_all：全表
- load_listed / load_delisted / load_suspended：按 list_status 快照
- load(*, ...)：仅关键字参数；集合查询（回测窗口 / 时点 / 单维度 / status）
- load_by_*：单维度查询糖方法（内部调用 load）
- filter_ids：多维度 include/exclude（策略股票池快捷过滤）
- load_filter_options：列出 filter 可用选项（供 CLI list stock.*）
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Union
import logging

from core.modules.data_manager.base_tables import BaseTableNames

from ... import BaseDataService


logger = logging.getLogger(__name__)

_LIST_STATUS_LISTED = "L"
_LIST_STATUS_DELISTED = "D"
_LIST_STATUS_SUSPENDED = "P"

# 策略 settings.data.stock_list_filter 与本 API 共用的维度名
FILTER_DIMENSIONS = frozenset(
    {"area", "industry", "board", "market", "list_status"}
)

_LIST_STATUS_OPTIONS: List[Dict[str, str]] = [
    {"value": _LIST_STATUS_LISTED, "label": "上市"},
    {"value": _LIST_STATUS_DELISTED, "label": "退市"},
    {"value": _LIST_STATUS_SUSPENDED, "label": "暂停上市"},
]

# Tushare 等源对「未退市」常写入 0 / 0.0，须视为无退市日（否则 PIT 会漏掉全体 L 股）
_PIT_DELIST_EMPTY_SQL = (
    "delist_date IS NULL OR delist_date = '' "
    "OR delist_date IN ('0', '0.0')"
)
_PERIOD_WHERE = f"list_date <= %s AND ({_PIT_DELIST_EMPTY_SQL} OR delist_date > %s)"

SURVIVORSHIP_PIT = "pit"
SURVIVORSHIP_SURVIVOR = "survivor"


class ListService(BaseDataService):
    """股票列表服务"""

    def __init__(self, data_manager: Any):
        super().__init__(data_manager)

        self._stock_list = data_manager.get_table(BaseTableNames.STOCK_LIST.value)
        self._boards = data_manager.get_table(BaseTableNames.BOARDS.value)
        self._markets = data_manager.get_table(BaseTableNames.MARKETS.value)
        self._areas = data_manager.get_table(BaseTableNames.AREAS.value)
        self._sw_industry = data_manager.get_table(BaseTableNames.SW_INDUSTRY.value)
        self._sw_stock_industry = data_manager.get_table(
            BaseTableNames.MAP_SW_STOCK_INDUSTRY.value
        )
        self._board_map = data_manager.get_table(BaseTableNames.MAP_STOCK_BOARD.value)
        self._market_map = data_manager.get_table(BaseTableNames.MAP_STOCK_MARKET.value)
        self._area_map = data_manager.get_table(BaseTableNames.MAP_STOCK_AREA.value)

    @property
    def sw_industry_model(self):
        return self._sw_industry

    @property
    def sw_stock_industry_model(self):
        return self._sw_stock_industry

    @property
    def boards_model(self):
        return self._boards

    @property
    def markets_model(self):
        return self._markets

    @property
    def areas_model(self):
        return self._areas

    @property
    def board_map_model(self):
        return self._board_map

    @property
    def market_map_model(self):
        return self._market_map

    @property
    def area_map_model(self):
        return self._area_map

    # ---------- 单股 ----------

    def load_single(self, stock_id: str) -> Optional[Dict[str, Any]]:
        return self._stock_list.load_by_id(stock_id)

    def load_meta(self, stock_id: str) -> Optional[Dict[str, Any]]:
        row = self.load_single(stock_id)
        if not row:
            return None
        # 出口即清洗：0 / 0.0 占位符 → 空，避免策略侧误判已退市
        delist = self._normalize_delist_date(row.get("delist_date"))
        return {
            "id": row.get("id"),
            "name": row.get("name"),
            "industry": self.industry_name(str(row.get("id") or "")),
            "list_status": row.get("list_status"),
            "list_date": row.get("list_date"),
            "delist_date": delist or "",
        }

    # ---------- 全表 / 按 status ----------

    def load_all(self, order_by: str = "id") -> List[Dict[str, Any]]:
        return self._sort_stocks(self._stock_list.load_all_stocks(), order_by)

    def load_listed(self, order_by: str = "id") -> List[Dict[str, Any]]:
        return self.load(list_status=_LIST_STATUS_LISTED, order_by=order_by)

    def load_delisted(self, order_by: str = "id") -> List[Dict[str, Any]]:
        return self.load(list_status=_LIST_STATUS_DELISTED, order_by=order_by)

    def load_suspended(self, order_by: str = "id") -> List[Dict[str, Any]]:
        return self.load(list_status=_LIST_STATUS_SUSPENDED, order_by=order_by)

    # ---------- 统一集合入口（仅关键字参数）----------

    def load(
        self,
        *,
        period_start: Optional[str] = None,
        period_end: Optional[str] = None,
        survivorship: Optional[str] = None,
        as_of_date: Optional[str] = None,
        list_status: Optional[Union[str, Sequence[str]]] = None,
        industry: Optional[Union[str, int]] = None,
        board: Optional[Union[str, int]] = None,
        market: Optional[Union[str, int]] = None,
        area: Optional[Union[str, int]] = None,
        order_by: str = "id",
    ) -> List[Dict[str, Any]]:
        """
        加载股票集合。查询模式互斥，优先级：
        period_start+period_end > as_of_date > 维度 > list_status > load_all。

        period（回测窗口参与者，``survivorship`` 控制退市边界）::

            pit（默认）::
                list_date <= period_end
                AND (无退市日 sentinel 或 delist_date > period_start)

            survivor（幸存者偏差演示）::
                list_date <= period_end
                AND (无退市日 sentinel 或 delist_date > period_end)

        as_of_date（某日仍在市）::
            list_date <= as_of_date
            AND (无退市日 sentinel 或 delist_date > as_of_date)
        """
        if period_start is not None or period_end is not None:
            if not period_start or not period_end:
                raise ValueError("period_start 与 period_end 须同时提供")
            if as_of_date:
                raise ValueError("period_* 与 as_of_date 不能同时使用")
            rows = self._stock_list.load(
                _PERIOD_WHERE,
                self._period_where_params(
                    period_start=period_start,
                    period_end=period_end,
                    survivorship=survivorship,
                ),
                order_by=f"{order_by} ASC",
            )
            return self._sort_stocks(rows, order_by)

        if as_of_date:
            rows = self._stock_list.load(
                _PERIOD_WHERE,
                (as_of_date, as_of_date),
                order_by=f"{order_by} ASC",
            )
            return self._sort_stocks(rows, order_by)

        if industry is not None:
            return self._load_by_sw_industry(industry, order_by)
        if board is not None:
            return self._load_by_dimension("board", board, order_by)
        if market is not None:
            return self._load_by_dimension("market", market, order_by)
        if area is not None:
            return self._load_by_dimension("area", area, order_by)

        if list_status is not None:
            statuses = (
                [list_status]
                if isinstance(list_status, str)
                else [str(s) for s in list_status if s]
            )
            if not statuses:
                return []
            placeholders = ",".join(["%s"] * len(statuses))
            rows = self._stock_list.load(
                f"list_status IN ({placeholders})",
                tuple(statuses),
                order_by=f"{order_by} ASC",
            )
            return self._sort_stocks(rows, order_by)

        return self.load_all(order_by=order_by)

    def load_by_industry(
        self,
        industry: Union[str, int],
        order_by: str = "id",
    ) -> List[Dict[str, Any]]:
        return self.load(industry=industry, order_by=order_by)

    def load_by_board(
        self,
        board: Union[str, int],
        order_by: str = "id",
    ) -> List[Dict[str, Any]]:
        return self.load(board=board, order_by=order_by)

    def load_by_market(
        self,
        market: Union[str, int],
        order_by: str = "id",
    ) -> List[Dict[str, Any]]:
        return self.load(market=market, order_by=order_by)

    def load_by_area(
        self,
        area: Union[str, int],
        order_by: str = "id",
    ) -> List[Dict[str, Any]]:
        return self.load(area=area, order_by=order_by)

    def filter_ids(
        self,
        *,
        include: Optional[Mapping[str, Sequence[Any]]] = None,
        exclude: Optional[Mapping[str, Sequence[Any]]] = None,
        universe: Optional[Sequence[str]] = None,
        order_by: str = "id",
    ) -> List[str]:
        """按维度 include/exclude 过滤股票 id。

        语义：
        - 同维多值 = 并集（OR）
        - 多维之间 = 交集（AND）
        - 先 include，再 exclude
        - 省略的块 / 空维度键不约束
        - ``universe`` 非空时结果与之取交（保留 universe 顺序再按 order_by 排序）

        维度：``area`` / ``industry`` / ``board`` / ``market`` / ``list_status``。
        """
        include_norm = self._normalize_filter_side(include, side="include")
        exclude_norm = self._normalize_filter_side(exclude, side="exclude")

        if universe is not None:
            ids: Set[str] = {
                str(sid).strip() for sid in universe if str(sid).strip()
            }
        else:
            ids = {
                str(row.get("id") or "").strip()
                for row in self.load_all(order_by=order_by)
                if str(row.get("id") or "").strip()
            }

        for dim, values in include_norm.items():
            matched = self._ids_for_dimension(dim, values)
            ids &= matched
            if not ids:
                return []

        for dim, values in exclude_norm.items():
            ids -= self._ids_for_dimension(dim, values)
            if not ids:
                return []

        return self._sort_id_list(ids, order_by=order_by)

    @classmethod
    def _normalize_filter_side(
        cls,
        raw: Optional[Mapping[str, Sequence[Any]]],
        *,
        side: str,
    ) -> Dict[str, List[Any]]:
        if raw is None:
            return {}
        if not isinstance(raw, Mapping):
            raise ValueError(f"stock list filter {side} 须为 dict")
        out: Dict[str, List[Any]] = {}
        for key, values in raw.items():
            dim = str(key or "").strip()
            if not dim:
                continue
            if dim not in FILTER_DIMENSIONS:
                raise ValueError(
                    f"stock list filter 未知维度 {dim!r}；"
                    f"允许: {', '.join(sorted(FILTER_DIMENSIONS))}"
                )
            normalized = cls._normalize_filter_values(values, dim=dim, side=side)
            if normalized:
                out[dim] = normalized
        return out

    @staticmethod
    def _normalize_filter_values(
        values: Any,
        *,
        dim: str,
        side: str,
    ) -> List[Any]:
        if values is None:
            return []
        if isinstance(values, (str, int)):
            items: Iterable[Any] = (values,)
        elif isinstance(values, Sequence):
            items = values
        else:
            raise ValueError(
                f"stock list filter {side}.{dim} 须为 list 或标量"
            )
        out: List[Any] = []
        seen: Set[str] = set()
        for item in items:
            if item is None:
                continue
            if isinstance(item, int):
                key = str(item)
                if key in seen:
                    continue
                seen.add(key)
                out.append(item)
                continue
            text = str(item).strip()
            if not text or text in seen:
                continue
            seen.add(text)
            out.append(text)
        return out

    def _ids_for_dimension(self, dim: str, values: Sequence[Any]) -> Set[str]:
        if not values:
            return set()
        if dim == "list_status":
            rows = self.load(list_status=[str(v) for v in values])
            return {
                str(row.get("id") or "").strip()
                for row in rows
                if str(row.get("id") or "").strip()
            }
        out: Set[str] = set()
        for value in values:
            if dim == "industry":
                rows = self.load(industry=value)
            elif dim == "board":
                rows = self.load(board=value)
            elif dim == "market":
                rows = self.load(market=value)
            elif dim == "area":
                rows = self.load(area=value)
            else:
                raise ValueError(f"stock list filter 未知维度 {dim!r}")
            for row in rows:
                sid = str(row.get("id") or "").strip()
                if sid:
                    out.add(sid)
        return out

    @staticmethod
    def _sort_id_list(ids: Set[str], *, order_by: str) -> List[str]:
        items = list(ids)
        if order_by and order_by != "id":
            # 仅 id 集合时无法按其它列排；退回 id
            logger.debug("filter_ids 仅返回 id，忽略 order_by=%s", order_by)
        items.sort()
        return items

    def load_filter_options(
        self,
        dim: Optional[str] = None,
        *,
        alive_only: bool = True,
    ) -> Dict[str, List[Dict[str, Any]]]:
        """列出 ``stock_list_filter`` / ``filter_ids`` 可用选项。

        返回 ``{dim: [{"value": ..., ...}, ...]}``。
        ``value`` 可直接写入 settings；industry 另含 ``code``（指数代码），
        market 另含 ``code``（若有）。

        ``dim`` 省略时返回全部维度；``alive_only`` 仅对字典表（area/board/market）生效。
        """
        if dim is None:
            dims = sorted(FILTER_DIMENSIONS)
        else:
            key = str(dim or "").strip()
            if key not in FILTER_DIMENSIONS:
                raise ValueError(
                    f"未知 filter 维度 {key!r}；"
                    f"允许: {', '.join(sorted(FILTER_DIMENSIONS))}"
                )
            dims = [key]

        out: Dict[str, List[Dict[str, Any]]] = {}
        for key in dims:
            if key == "list_status":
                out[key] = [dict(row) for row in _LIST_STATUS_OPTIONS]
            elif key == "industry":
                out[key] = self._load_industry_options()
            else:
                out[key] = self._load_dict_dimension_options(
                    key, alive_only=alive_only
                )
        return out

    def _load_industry_options(self) -> List[Dict[str, Any]]:
        if not self._sw_industry:
            return []
        rows = self._sw_industry.load("level = %s", ("L1",)) or []
        options: List[Dict[str, Any]] = []
        for row in rows:
            name = str(row.get("name") or "").strip()
            code = str(row.get("id") or "").strip()
            if not name and not code:
                continue
            item: Dict[str, Any] = {
                # filter_ids 接受一级名称或指数代码；展示优先名称
                "value": name or code,
                "label": name or code,
            }
            if code:
                item["code"] = code
            options.append(item)
        options.sort(key=lambda r: str(r.get("value") or ""))
        return options

    def _load_dict_dimension_options(
        self,
        dim: str,
        *,
        alive_only: bool,
    ) -> List[Dict[str, Any]]:
        model = {
            "area": self._areas,
            "board": self._boards,
            "market": self._markets,
        }.get(dim)
        if not model:
            return []
        if alive_only:
            rows = model.load("is_alive = %s", (1,)) or []
        else:
            rows = model.load("1=1") or []
        options: List[Dict[str, Any]] = []
        for row in rows:
            value = str(row.get("value") or "").strip()
            if not value:
                continue
            item: Dict[str, Any] = {"value": value, "label": value}
            if dim == "market":
                code = str(row.get("code") or "").strip()
                if code:
                    item["code"] = code
            options.append(item)
        options.sort(key=lambda r: str(r.get("value") or ""))
        return options

    @staticmethod
    def normalize_survivorship(raw: Any) -> str:
        mode = str(raw or SURVIVORSHIP_PIT).strip().lower()
        if mode in (SURVIVORSHIP_PIT, SURVIVORSHIP_SURVIVOR):
            return mode
        return SURVIVORSHIP_PIT

    @classmethod
    def _period_where_params(
        cls,
        *,
        period_start: str,
        period_end: str,
        survivorship: Optional[str],
    ) -> tuple[str, str]:
        mode = cls.normalize_survivorship(survivorship)
        if mode == SURVIVORSHIP_SURVIVOR:
            return (period_end, period_end)
        return (period_end, period_start)

    @staticmethod
    def _normalize_delist_date(raw: Any) -> Optional[str]:
        """将源数据中的占位退市日（0 / 0.0）视为未退市。"""
        from core.modules.data_manager.contracts import normalize_delist_date

        return normalize_delist_date(raw)

    @staticmethod
    def is_tradable_on(stock: Dict[str, Any], trade_date: str) -> bool:
        """模拟日是否可交易（资格层；执行层仍以 K 线是否存在为准）。"""
        listed = str(stock.get("list_date") or "").strip()
        if listed and trade_date < listed:
            return False
        delisted = ListService._normalize_delist_date(stock.get("delist_date"))
        if delisted and trade_date >= delisted:
            return False
        return True

    def save(self, stocks: List[Dict[str, Any]]) -> int:
        return self._stock_list.save_stocks(stocks)

    def ensure_and_sync_boards(self, values: List[str]) -> Dict[str, int]:
        return self._ensure_and_sync_dimension_batch(self._boards, values) if self._boards else {}

    def ensure_and_sync_markets(self, values: List[str]) -> Dict[str, int]:
        return self._ensure_and_sync_market_batch(self._markets, values) if self._markets else {}

    def ensure_and_sync_areas(self, values: List[str]) -> Dict[str, int]:
        return self._ensure_and_sync_dimension_batch(self._areas, values) if self._areas else {}

    def _load_by_dimension(
        self,
        dimension: str,
        value: Union[str, int],
        order_by: str,
    ) -> List[Dict[str, Any]]:
        resolvers = {
            "board": (self._resolve_board_id, self._board_map, "board_id"),
            "market": (self._resolve_market_id, self._market_map, "market_id"),
            "area": (self._resolve_area_id, self._area_map, "area_id"),
        }
        resolve_id, map_model, id_column = resolvers[dimension]
        dim_id = resolve_id(value)
        if dim_id is None or not map_model:
            return []
        return self._load_stocks_by_map(map_model, id_column, dim_id, order_by)

    def _load_stocks_by_map(
        self,
        map_model,
        id_column: str,
        dimension_id: int,
        order_by: str,
    ) -> List[Dict[str, Any]]:
        map_rows = map_model.load(f"{id_column} = %s", (dimension_id,))
        stock_ids = [r["stock_id"] for r in map_rows if r.get("stock_id")]
        if not stock_ids:
            return []
        placeholders = ",".join(["%s"] * len(stock_ids))
        stocks = self._stock_list.load(
            f"id IN ({placeholders})",
            tuple(stock_ids),
            order_by=f"{order_by} ASC",
        )
        return self._sort_stocks(stocks, order_by)

    def industry_name(self, stock_id: str) -> str:
        """股票当前申万一级行业名。没有成分时返回空字符串。"""
        names = self.industry_name_map([stock_id] if stock_id else [])
        return names.get(stock_id, "")

    def industry_name_map(self, stock_ids: Optional[Sequence[str]] = None) -> Dict[str, str]:
        """stock_id → 申万一级行业名。stock_ids 为空时返回全部成分。"""
        if not self._sw_industry or not self._sw_stock_industry:
            return {}
        level1 = self._sw_industry.load("level = %s", ("L1",)) or []
        code_to_name = {
            str(row.get("id")): str(row.get("name") or "")
            for row in level1
            if row.get("id")
        }
        wanted = [str(sid).strip() for sid in (stock_ids or []) if str(sid).strip()]
        if wanted:
            placeholders = ",".join(["%s"] * len(wanted))
            rows = self._sw_stock_industry.load(
                f"stock_id IN ({placeholders})",
                tuple(wanted),
            )
        else:
            rows = self._sw_stock_industry.load("1=1")
        out: Dict[str, str] = {}
        for row in rows or []:
            sid = str(row.get("stock_id") or "").strip()
            if sid:
                out[sid] = code_to_name.get(str(row.get("l1_code") or ""), "")
        return out

    def _load_by_sw_industry(self, industry: Union[str, int], order_by: str) -> List[Dict[str, Any]]:
        code = self._resolve_sw_l1_code(industry)
        if not code or not self._sw_stock_industry:
            return []
        map_rows = self._sw_stock_industry.load("l1_code = %s", (code,)) or []
        stock_ids = [row["stock_id"] for row in map_rows if row.get("stock_id")]
        if not stock_ids:
            return []
        placeholders = ",".join(["%s"] * len(stock_ids))
        stocks = self._stock_list.load(
            f"id IN ({placeholders})",
            tuple(stock_ids),
            order_by=f"{order_by} ASC",
        )
        return self._sort_stocks(stocks, order_by)

    def _resolve_sw_l1_code(self, industry: Union[str, int]) -> Optional[str]:
        text = str(industry or "").strip()
        if not text or not self._sw_industry:
            return None
        if text.endswith(".SI"):
            row = self._sw_industry.load_one("id = %s AND level = %s", (text, "L1"))
            return text if row else None
        row = self._sw_industry.load_one("name = %s AND level = %s", (text, "L1"))
        if row and row.get("id"):
            return str(row["id"])
        return None

    def _resolve_board_id(self, board: Union[str, int]) -> Optional[int]:
        if isinstance(board, int):
            return board
        row = self._boards.load_one("value = %s", (board,)) if self._boards else None
        return int(row["id"]) if row and row.get("id") is not None else None

    def _resolve_market_id(self, market: Union[str, int]) -> Optional[int]:
        if isinstance(market, int):
            return market
        row = self._markets.load_one("value = %s", (market,)) if self._markets else None
        if row and row.get("id") is not None:
            return int(row["id"])
        if self._markets:
            row = self._markets.load_one("code = %s", (market,))
            if row and row.get("id") is not None:
                return int(row["id"])
        return None

    def _resolve_area_id(self, area: Union[str, int]) -> Optional[int]:
        if isinstance(area, int):
            return area
        row = self._areas.load_one("value = %s", (area,)) if self._areas else None
        return int(row["id"]) if row and row.get("id") is not None else None

    def _ensure_and_sync_dimension_batch(
        self,
        model,
        current_values: List[str],
        value_col: str = "value",
    ) -> Dict[str, int]:
        if not model or not current_values:
            if model:
                self._sync_dimension_alive(model, [], value_col)
            return {}

        vals = tuple(current_values)
        # 勿用双引号包列名：MySQL 默认把 "value" 当字符串字面量，导致 IN 永远匹配不到行
        existing = model.load(f"{value_col} IN %s", (vals,))
        val_to_id: Dict[str, int] = {
            row[value_col]: int(row["id"])
            for row in existing
            if row.get(value_col) and row.get("id") is not None
        }
        new_values = [v for v in current_values if v not in val_to_id]

        if new_values:
            rows = [{"value": v, "is_alive": 1} for v in new_values]
            model.insert_many(rows)
            new_rows = model.load(f"{value_col} IN %s", (tuple(new_values),))
            for row in new_rows:
                if row.get(value_col) and row.get("id") is not None:
                    val_to_id[row[value_col]] = int(row["id"])

        self._sync_dimension_alive(model, current_values, value_col)
        return {v: val_to_id[v] for v in current_values if v in val_to_id}

    def _ensure_and_sync_market_batch(
        self,
        model,
        current_values: List[str],
    ) -> Dict[str, int]:
        if not model or not current_values:
            if model:
                self._sync_dimension_alive(model, [], "value")
            return {}

        vals = tuple(current_values)
        existing = model.load("value IN %s", (vals,))
        val_to_id: Dict[str, int] = {
            row["value"]: int(row["id"])
            for row in existing
            if row.get("value") and row.get("id") is not None
        }
        new_values = [v for v in current_values if v not in val_to_id]

        if new_values:
            rows = []
            for v in new_values:
                payload: Dict[str, Any] = {"value": v, "is_alive": 1}
                if v in ("SSE", "SZSE", "BSE"):
                    payload["code"] = v
                rows.append(payload)
            model.insert_many(rows)
            new_rows = model.load("value IN %s", (tuple(new_values),))
            for row in new_rows:
                if row.get("value") and row.get("id") is not None:
                    val_to_id[row["value"]] = int(row["id"])

        self._sync_dimension_alive(model, current_values, "value")
        return {v: val_to_id[v] for v in current_values if v in val_to_id}

    def _sync_dimension_alive(
        self, model, current_values: List[str], value_col: str = "value"
    ) -> None:
        try:
            unique_keys = model.get_primary_keys()
        except ValueError:
            return
        if current_values:
            vals = tuple(current_values)
            rows_deactivate = model.load(f"{value_col} NOT IN %s", (vals,))
            if rows_deactivate:
                for r in rows_deactivate:
                    r["is_alive"] = 0
                model.upsert(rows_deactivate, unique_keys)
            rows_activate = model.load(f"{value_col} IN %s", (vals,))
            if rows_activate:
                for r in rows_activate:
                    r["is_alive"] = 1
                model.upsert(rows_activate, unique_keys)
        else:
            rows_all = model.load("1=1")
            if rows_all:
                for r in rows_all:
                    r["is_alive"] = 0
                model.upsert(rows_all, unique_keys)

    def _sort_stocks(self, stocks: List[Dict[str, Any]], order_by: str) -> List[Dict[str, Any]]:
        if order_by:
            try:
                stocks.sort(key=lambda x: x.get(order_by, ""))
            except Exception as e:
                logger.warning("排序失败，使用默认排序: %s", e)
                stocks.sort(key=lambda x: x.get("id", ""))
        return stocks

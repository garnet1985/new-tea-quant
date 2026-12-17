#!/usr/bin/env python3
"""单市场规则集（由合并后的 JSON 构造）。"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence, Tuple

from core.modules.market_rules.core.services import (
    AbsoluteLimitService,
    AmplitudeLimitService,
    LotSizeService,
    SettlementService,
    TickService,
    TradabilityService,
)
from core.modules.market_rules.core.services.lot_size_service import LotSizeResolved
from core.modules.market_rules.core.services.tick_service import TickResolved
from core.modules.market_rules.core.services.tradability_service import TradableGate


class MarketRuleset:
    """一份已解析的市场交易规则。"""

    def __init__(self, settings: Dict[str, Any]) -> None:
        if not isinstance(settings, dict):
            raise TypeError("settings must be a dict")
        self._raw = settings
        self._init_from_settings(settings)

    def _init_from_settings(self, settings: Dict[str, Any]) -> None:
        meta = settings.get("meta") if isinstance(settings.get("meta"), dict) else {}
        trading = settings.get("trading") if isinstance(settings.get("trading"), dict) else {}
        amplitude = (
            settings.get("amplitude_limit")
            if isinstance(settings.get("amplitude_limit"), dict)
            else {}
        )
        lot = settings.get("lot_size") if isinstance(settings.get("lot_size"), dict) else {}

        self._market_id = str(settings.get("market_id") or "").strip()
        self._name = str(meta.get("name") or "").strip()
        self._description = str(meta.get("description") or "").strip()
        self._meta = dict(meta)
        self._trading = dict(trading)
        from core.modules.market_rules.core.session_bars import parse_session

        self._session = parse_session(settings.get("session"))

        self._default_ratio = float(amplitude.get("default_ratio", 0.0) or 0.0)
        self._price_decimals = int(amplitude.get("price_round_decimals", 2) or 2)
        self._amplitude_mode = str(amplitude.get("mode") or "ratio").strip().lower()
        self._absolute_bands = AbsoluteLimitService.parse_bands(amplitude.get("bands"))
        self._allow_enter_at_limit_up = bool(
            amplitude.get("allow_enter_at_limit_up", False)
        )
        self._allow_exit_at_limit_down = bool(
            amplitude.get("allow_exit_at_limit_down", False)
        )
        self._default_risk_goals = AmplitudeLimitService.parse_risk_ratios(
            amplitude.get("default_risk")
        )
        self._amplitude_entries = AmplitudeLimitService.parse_entries(
            amplitude, self._default_ratio
        )

        tick_cfg = settings.get("tick") if isinstance(settings.get("tick"), dict) else {}
        self._tick_default_size, self._tick_bands = TickService.parse_config(tick_cfg)

        self._default_min_lot = max(int(lot.get("default_min_lot", 1) or 1), 1)
        self._default_lot_step = max(int(lot.get("default_lot_step", 1) or 1), 1)
        self._lot_entries = LotSizeService.parse_entries(
            lot, self._default_min_lot, self._default_lot_step
        )

        maps = (
            settings.get("instrument_maps")
            if isinstance(settings.get("instrument_maps"), dict)
            else {}
        )
        lot_map = maps.get("lot") if isinstance(maps.get("lot"), dict) else {}
        self._lot_map_source = str(lot_map.get("source") or "").strip().lower()
        self._lot_map_field = str(lot_map.get("field") or "board_lot").strip() or "board_lot"
        self._lot_overrides: Dict[str, LotSizeResolved] = {}
        overrides = lot_map.get("overrides") if isinstance(lot_map.get("overrides"), dict) else {}
        for sid, raw in overrides.items():
            key = str(sid or "").strip()
            if not key:
                continue
            if not isinstance(raw, dict):
                continue
            try:
                min_lot = max(int(raw.get("min_lot", self._default_min_lot)), 1)
            except (TypeError, ValueError):
                min_lot = self._default_min_lot
            try:
                lot_step = max(int(raw.get("lot_step", min_lot)), 1)
            except (TypeError, ValueError):
                lot_step = min_lot
            self._lot_overrides[key] = LotSizeResolved(
                min_lot=min_lot,
                lot_step=lot_step,
                board_entry_key="instrument_map",
            )

        self._sell_restriction_t_plus = int(trading.get("sell_restriction_t_plus") or 0)
        self._settlement_t_plus = int(trading.get("settlement_t_plus") or 0)
        self._allow_short = bool(trading.get("allow_short", False))
        try:
            self._min_notional = float(trading.get("min_notional", 0) or 0)
        except (TypeError, ValueError):
            self._min_notional = 0.0

        costs = settings.get("costs") if isinstance(settings.get("costs"), dict) else {}
        comps = costs.get("fee_components")
        self._fee_components: List[Dict[str, Any]] = (
            [dict(x) for x in comps if isinstance(x, dict)] if isinstance(comps, list) else []
        )

        tags = settings.get("risk_tags")
        self._risk_tags: List[Dict[str, Any]] = (
            [dict(x) for x in tags if isinstance(x, dict)] if isinstance(tags, list) else []
        )
        self._sampling_strata = self._parse_sampling_strata(settings.get("sampling"))
        self._parsed_risk_tags = TradabilityService.parse_tags(self._risk_tags)

    @property
    def market_id(self) -> str:
        return self._market_id

    @property
    def name(self) -> str:
        return self._name

    @property
    def description(self) -> str:
        return self._description

    @property
    def raw_settings(self) -> Dict[str, Any]:
        return self._raw

    # ---------- L1 meta / trading ----------

    def calendar_market_id(self) -> str:
        return str(self._meta.get("calendar") or "").strip()

    def timezone(self) -> str:
        """优先 ``session.timezone``，否则 ``meta.timezone``。"""
        tz = str(self._session.get("timezone") or "").strip()
        if tz:
            return tz
        return str(self._meta.get("timezone") or "").strip()

    def session(self) -> Dict[str, Any]:
        """日内时段模板（``segments``: ``[{start,end},…]`` HHMM）；无配置则空 dict。"""
        return dict(self._session)

    def is_regular_session_closed(self, *, now=None) -> bool:
        """常规连续竞价是否已收盘（见 ``session_bars.is_regular_session_closed``）。"""
        from core.modules.market_rules.core.session_bars import is_regular_session_closed

        return bool(is_regular_session_closed(self._session, now=now))

    def currency(self) -> str:
        return str(self._meta.get("currency") or "").strip()

    def trading_days_per_year(self) -> int:
        raw = self._meta.get("trading_days_per_year")
        try:
            days = int(raw)
        except (TypeError, ValueError):
            raise ValueError(
                f"market {self._market_id!r} meta.trading_days_per_year 无效: {raw!r}"
            ) from None
        if days <= 0:
            raise ValueError(
                f"market {self._market_id!r} meta.trading_days_per_year 须为正: {days}"
            )
        return days

    def risk_free_key(self) -> str:
        return str(self._meta.get("risk_free_key") or "").strip()

    def auto_inject_contract_keys(self) -> Tuple[str, ...]:
        """策略旁路自动注入的 ``data_key`` 列表（risk_tags 推导）。

        取 ``match_on: data_period``（停牌等时段）与
        ``match_on: status_tags``（ST 等状态）标签声明的 ``data_key``；
        虚拟 key（IPO 窗，由 ``stock.list`` + ``trade.calendar`` 推导）不注入。
        """
        from core.modules.market_rules.constants.period_provider import IPO_DATA_KEYS

        keys = set()
        for tag in self._risk_tags:
            matching = tag.get("matching") if isinstance(tag, dict) else None
            if not isinstance(matching, dict):
                continue
            if str(matching.get("match_on") or "").strip().lower() not in (
                "data_period",
                "status_tags",
            ):
                continue
            data_key = str(matching.get("data_key") or "").strip()
            if data_key:
                keys.add(data_key)
        return tuple(sorted(keys - set(IPO_DATA_KEYS)))

    def universe_id_pattern(self) -> str:
        """默认宇宙 id 正则（完整 ``stock_id``，如 ``\\.HK$``）；空 = 不过滤。"""
        return str(self._data_block().get("universe_id_pattern") or "").strip()

    def _data_block(self) -> Dict[str, Any]:
        block = self._raw.get("data")
        return block if isinstance(block, dict) else {}

    @staticmethod
    def _parse_sampling_strata(raw: Any) -> Tuple[Dict[str, Any], ...]:
        """``sampling.strata`` → 按 matching.priority / pattern 长度降序。"""
        from core.modules.market_rules.core.services.matching_service import (
            MatchingService,
        )

        block = raw if isinstance(raw, dict) else {}
        items = block.get("strata")
        if not isinstance(items, list):
            return ()
        parsed: List[Dict[str, Any]] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            sid = str(item.get("id") or "").strip()
            matching = item.get("matching")
            if not sid or not isinstance(matching, dict):
                continue
            if not MatchingService.id_pattern_of(matching):
                continue
            parsed.append(
                {
                    "id": sid,
                    "description": str(item.get("description") or "").strip(),
                    "matching": dict(matching),
                }
            )
        parsed.sort(
            key=lambda row: MatchingService.matching_rank(row["matching"]),
            reverse=True,
        )
        return tuple(parsed)

    def sampling_strata(self) -> List[Dict[str, Any]]:
        """分层采样键 ``[{id, description, matching}, ...]``；空 = 不支持 stratified。"""
        return [dict(x) for x in self._sampling_strata]

    def classify_sampling_stratum(self, stock_id: str) -> str:
        """按 ``sampling.strata`` 分类；未命中 → ``other``。"""
        from core.modules.market_rules.core.services.matching_service import (
            MatchingService,
        )

        for row in self._sampling_strata:
            if MatchingService.match_stock_id(stock_id, row["matching"]):
                return str(row["id"])
        return "other"

    def pnl_color_rule(self) -> str:
        raw = str(self._meta.get("pnl_color_rule") or "").strip().lower()
        if raw not in ("red_up", "green_up"):
            raise ValueError(
                f"market {self._market_id!r} meta.pnl_color_rule 须为 red_up/green_up，收到: {raw!r}"
            )
        return raw

    def fee_components(self) -> List[Dict[str, Any]]:
        return [dict(x) for x in self._fee_components]

    def known_risk_tags(self) -> List[str]:
        ids: List[str] = []
        for tag in self._risk_tags:
            tid = str(tag.get("id") or "").strip()
            if tid:
                ids.append(tid)
        return ids

    def allow_short(self) -> bool:
        return self._allow_short

    def sell_restriction_t_plus(self) -> int:
        return self._sell_restriction_t_plus

    def settlement_t_plus(self) -> int:
        """交收说明天数（不驱动卖出门闸）。"""
        return self._settlement_t_plus

    def min_notional(self) -> float:
        """最低名义金额（如澳 marketable parcel）；0 表示不启用。"""
        return float(self._min_notional or 0.0)

    def allow_enter_at_limit_up(self) -> bool:
        return self._allow_enter_at_limit_up

    def allow_exit_at_limit_down(self) -> bool:
        return self._allow_exit_at_limit_down

    def is_notional_sufficient(self, price: float, quantity: int) -> bool:
        need = self.min_notional()
        if need <= 0:
            return True
        return float(price or 0.0) * int(quantity or 0) >= need

    # ---------- amplitude ----------

    def _uses_absolute_bands(self) -> bool:
        return self._amplitude_mode == "absolute_bands" and bool(self._absolute_bands)

    def _has_active_limit(self, ratio: float) -> bool:
        if float(ratio or 0.0) > 0:
            return True
        return self._uses_absolute_bands()

    def active_risk_tag_ids(self, stock_id: str, as_of_date: str) -> List[str]:
        from core.modules.market_rules.market_rules import MarketRules

        return TradabilityService.active_tag_ids(
            stock_id,
            as_of_date,
            self._parsed_risk_tags,
            period_provider=MarketRules.period_provider(),
        )

    def get_limit_ratio(self) -> float:
        return self._default_ratio

    def get_limit_ratio_for_stock(
        self,
        stock_id: str,
        status_tags: Optional[Sequence[str]] = None,
        *,
        as_of_date: str = "",
    ) -> float:
        if as_of_date:
            override = TradabilityService.amplitude_ratio_override(
                self.active_risk_tag_ids(stock_id, as_of_date),
                self._parsed_risk_tags,
            )
            if override is not None:
                return float(override)
        return AmplitudeLimitService.resolve_ratio(
            stock_id,
            status_tags,
            self._amplitude_entries,
            self._default_ratio,
            self._default_risk_goals,
            as_of_date=as_of_date,
        )

    def compute_limit_prices(self, prev_close: float) -> Tuple[float, float]:
        if self._uses_absolute_bands():
            return AbsoluteLimitService.compute_limit_prices(
                prev_close, self._absolute_bands, price_decimals=self._price_decimals
            )
        return AmplitudeLimitService.compute_limit_prices(
            prev_close, self._default_ratio, self._price_decimals
        )

    def compute_limit_prices_for_stock(
        self,
        prev_close: float,
        stock_id: str,
        status_tags: Optional[Sequence[str]] = None,
        *,
        as_of_date: str = "",
    ) -> Tuple[float, float]:
        ratio = self.get_limit_ratio_for_stock(
            stock_id, status_tags, as_of_date=as_of_date
        )
        if float(ratio or 0.0) <= 0:
            if as_of_date and TradabilityService.amplitude_ratio_override(
                self.active_risk_tag_ids(stock_id, as_of_date),
                self._parsed_risk_tags,
            ) is not None:
                return 0.0, 0.0
            if not self._uses_absolute_bands():
                return 0.0, 0.0
            return AbsoluteLimitService.compute_limit_prices(
                prev_close, self._absolute_bands, price_decimals=self._price_decimals
            )
        if self._uses_absolute_bands():
            return AbsoluteLimitService.compute_limit_prices(
                prev_close, self._absolute_bands, price_decimals=self._price_decimals
            )
        return AmplitudeLimitService.compute_limit_prices(
            prev_close, ratio, self._price_decimals
        )

    def is_within_price_limit(self, current_price: float, prev_close: float) -> bool:
        if not self._has_active_limit(self._default_ratio):
            return True
        limit_up, limit_down = self.compute_limit_prices(prev_close)
        if limit_up <= 0 and limit_down <= 0:
            return True
        return AmplitudeLimitService.is_within_limit(current_price, limit_up, limit_down)

    def is_within_price_limit_for_stock(
        self,
        current_price: float,
        prev_close: float,
        stock_id: str,
        status_tags: Optional[Sequence[str]] = None,
        *,
        as_of_date: str = "",
    ) -> bool:
        ratio = self.get_limit_ratio_for_stock(
            stock_id, status_tags, as_of_date=as_of_date
        )
        if not self._has_active_limit(ratio):
            return True
        limit_up, limit_down = self.compute_limit_prices_for_stock(
            prev_close, stock_id, status_tags, as_of_date=as_of_date
        )
        if limit_up <= 0 and limit_down <= 0:
            return True
        return AmplitudeLimitService.is_within_limit(current_price, limit_up, limit_down)

    def is_at_limit_up(
        self,
        price: float,
        prev_close: float,
        stock_id: str,
        status_tags: Optional[Sequence[str]] = None,
        *,
        as_of_date: str = "",
    ) -> bool:
        if float(prev_close or 0.0) <= 0 or float(price or 0.0) <= 0:
            return False
        ratio = self.get_limit_ratio_for_stock(
            stock_id, status_tags, as_of_date=as_of_date
        )
        if not self._has_active_limit(ratio):
            return False
        limit_up, _ = self.compute_limit_prices_for_stock(
            prev_close, stock_id, status_tags, as_of_date=as_of_date
        )
        if limit_up <= 0:
            return False
        eff_ratio = ratio if float(ratio or 0.0) > 0 else 1.0
        return AmplitudeLimitService.is_at_limit_up(
            price, limit_up, ratio=eff_ratio, price_decimals=self._price_decimals
        )

    def is_one_word_limit_up(
        self,
        open_price: float,
        high: float,
        low: float,
        close: float,
        prev_close: float,
        stock_id: str,
        status_tags: Optional[Sequence[str]] = None,
        *,
        as_of_date: str = "",
    ) -> bool:
        """日线一字涨停：OHLC 均贴该股当日涨停价。"""
        if float(prev_close or 0.0) <= 0:
            return False
        ratio = self.get_limit_ratio_for_stock(
            stock_id, status_tags, as_of_date=as_of_date
        )
        if not self._has_active_limit(ratio):
            return False
        limit_up, _ = self.compute_limit_prices_for_stock(
            prev_close, stock_id, status_tags, as_of_date=as_of_date
        )
        if limit_up <= 0:
            return False
        eff_ratio = ratio if float(ratio or 0.0) > 0 else 1.0
        return AmplitudeLimitService.is_one_word_limit_up(
            open_price,
            high,
            low,
            close,
            limit_up,
            ratio=eff_ratio,
            price_decimals=self._price_decimals,
        )

    def is_at_limit_down(
        self,
        price: float,
        prev_close: float,
        stock_id: str,
        status_tags: Optional[Sequence[str]] = None,
        *,
        as_of_date: str = "",
    ) -> bool:
        if float(prev_close or 0.0) <= 0 or float(price or 0.0) <= 0:
            return False
        ratio = self.get_limit_ratio_for_stock(
            stock_id, status_tags, as_of_date=as_of_date
        )
        if not self._has_active_limit(ratio):
            return False
        _, limit_down = self.compute_limit_prices_for_stock(
            prev_close, stock_id, status_tags, as_of_date=as_of_date
        )
        if limit_down <= 0:
            return False
        eff_ratio = ratio if float(ratio or 0.0) > 0 else 1.0
        return AmplitudeLimitService.is_at_limit_down(
            price, limit_down, ratio=eff_ratio, price_decimals=self._price_decimals
        )

    def is_one_word_limit_down(
        self,
        open_price: float,
        high: float,
        low: float,
        close: float,
        prev_close: float,
        stock_id: str,
        status_tags: Optional[Sequence[str]] = None,
        *,
        as_of_date: str = "",
    ) -> bool:
        """日线一字跌停：OHLC 均贴该股当日跌停价。"""
        if float(prev_close or 0.0) <= 0:
            return False
        ratio = self.get_limit_ratio_for_stock(
            stock_id, status_tags, as_of_date=as_of_date
        )
        if not self._has_active_limit(ratio):
            return False
        _, limit_down = self.compute_limit_prices_for_stock(
            prev_close, stock_id, status_tags, as_of_date=as_of_date
        )
        if limit_down <= 0:
            return False
        eff_ratio = ratio if float(ratio or 0.0) > 0 else 1.0
        return AmplitudeLimitService.is_one_word_limit_down(
            open_price,
            high,
            low,
            close,
            limit_down,
            ratio=eff_ratio,
            price_decimals=self._price_decimals,
        )

    # ---------- lot ----------
    # ---------- lot ----------

    def get_min_lot(self) -> int:
        return self._default_min_lot

    def get_lot_step(self) -> int:
        return self._default_lot_step

    def resolve_lot_size(self, stock_id: str) -> LotSizeResolved:
        """手数：instrument_maps.lot（overrides / data）→ 板块 rules → default。"""
        sid = str(stock_id or "").strip()
        if sid and sid in self._lot_overrides:
            return self._lot_overrides[sid]
        if sid and self._lot_map_source == "data":
            from core.modules.market_rules.market_rules import MarketRules

            provider = MarketRules.lot_field_provider()
            if provider is not None:
                try:
                    raw = provider(sid, self._lot_map_field)
                except Exception:
                    raw = None
                if raw is not None:
                    try:
                        n = max(int(raw), 1)
                    except (TypeError, ValueError):
                        n = 0
                    if n > 0:
                        return LotSizeResolved(
                            min_lot=n,
                            lot_step=n,
                            board_entry_key="instrument_map",
                        )
        return LotSizeService.resolve(
            stock_id, self._lot_entries, self._default_min_lot, self._default_lot_step
        )

    def is_valid_quantity(self, quantity: int) -> bool:
        resolved = LotSizeService.resolve(
            None, self._lot_entries, self._default_min_lot, self._default_lot_step
        )
        return LotSizeService.is_valid_quantity(quantity, resolved)

    def is_valid_quantity_for_stock(self, quantity: int, stock_id: str) -> bool:
        resolved = self.resolve_lot_size(stock_id)
        return LotSizeService.is_valid_quantity(quantity, resolved)

    def floor_quantity(self, target_quantity: int) -> int:
        resolved = LotSizeService.resolve(
            None, self._lot_entries, self._default_min_lot, self._default_lot_step
        )
        return LotSizeService.floor_quantity(target_quantity, resolved)

    def floor_quantity_for_stock(self, target_quantity: int, stock_id: str) -> int:
        return LotSizeService.floor_quantity(target_quantity, self.resolve_lot_size(stock_id))

    def is_valid_sell_quantity_for_stock(
        self, quantity: int, remaining: int, stock_id: str
    ) -> bool:
        return LotSizeService.is_valid_sell_quantity(
            quantity, remaining, self.resolve_lot_size(stock_id)
        )

    def floor_sell_quantity_for_stock(
        self, target_quantity: int, remaining: int, stock_id: str
    ) -> int:
        return LotSizeService.floor_sell_quantity(
            target_quantity, remaining, self.resolve_lot_size(stock_id)
        )

    # ---------- tick ----------

    def tick_size(self, price: float) -> float:
        return TickService.resolve(
            price, default_size=self._tick_default_size, bands=self._tick_bands
        ).size

    def resolve_tick(self, price: float) -> TickResolved:
        return TickService.resolve(
            price, default_size=self._tick_default_size, bands=self._tick_bands
        )

    def round_price_to_tick(self, price: float, *, mode: str = "nearest") -> float:
        tick = self.tick_size(price)
        return TickService.round_to_tick(price, tick, mode=mode)

    # ---------- tradable ----------

    def tradable_gate(self, stock_id: str, as_of_date: str) -> TradableGate:
        active = self.active_risk_tag_ids(stock_id, as_of_date)
        return TradabilityService.resolve_tradable_gate(active, self._parsed_risk_tags)

    def is_tradable(
        self,
        stock_id: str,
        as_of_date: str,
        *,
        side: str = "both",
    ) -> bool:
        """停牌等 tradable 门闸；``side``=enter/exit/both。"""
        gate = self.tradable_gate(stock_id, as_of_date)
        s = str(side or "both").strip().lower()
        if s in ("enter", "buy", "open"):
            return gate.allow_enter
        if s in ("exit", "sell", "close"):
            return gate.allow_exit
        return gate.allow_enter and gate.allow_exit

    # ---------- sell restriction ----------

    def is_allowed_to_sell(self, days_held: int) -> bool:
        return SettlementService.is_allowed_to_sell(
            days_held, self._sell_restriction_t_plus
        )


__all__ = ["MarketRuleset"]

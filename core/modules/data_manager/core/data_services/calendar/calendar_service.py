"""
日历服务（CalendarService）

职责：
- 封装交易日相关的查询和缓存
- 提供日期相关的业务方法

对外读入口：
- ``get_latest_completed_trading_date()``：计算侧 latest completed 权威 API
  （优先 ``assumed_latest_completed_trading_date``；否则 DB 日历 → real-world → K 线 MAX → 猜测）。
  data source renew 截止请用 ``renew_progress.sync_market_day``（不读 assumed）。

网络侧（Scanner 严格模式 / unified API fallback）：
- ``get_real_world_latest_completed_trading_date()``：经注入的 fetcher（通常由 DS 注册）探测；
  无 fetcher 或失败时周末猜测。不读 ``sys_data_trade_calendar``。
"""
from core.infra.cmd_layout import i
from datetime import datetime, timedelta
from typing import Any, ClassVar, Callable, List, Optional, Tuple
import logging
import threading
import json

from core.infra.project_context import ProjectContext
from core.infra.utils import Utils
from core.modules.data_manager.base_tables import BaseTableNames

from .. import BaseDataService


logger = logging.getLogger(__name__)

RealWorldFetcher = Callable[[], Optional[Tuple[str, str]]]


def _resolve_calendar_market(market: str = "") -> str:
    """空 market → ``MarketRules.resolve_calendar_market_id()``（不偷 SSE）。"""
    mid = str(market or "").strip()
    if mid:
        return mid
    from core.modules.market_rules import MarketRules

    return MarketRules.resolve_calendar_market_id()


class CalendarService(BaseDataService):
    """
    日历服务

    使用方式：
        calendar = CalendarService(data_manager)
        latest_date = calendar.get_latest_completed_trading_date()
    """
    
    # 类级别的内存缓存（进程内共享，供 real-world 网络路径使用）
    _memory_cache: ClassVar[dict] = {
        "last_trading_date": None,      # 上次交易日（YYYYMMDD）
        "last_request_date": None,       # 上次请求日期（YYYYMMDD）
        "lock": threading.Lock()         # 线程锁
    }
    _assumed_latest_logged = False
    _real_world_fetcher: Optional[RealWorldFetcher] = None

    @classmethod
    def register_real_world_fetcher(cls, fetcher: Optional[RealWorldFetcher]) -> None:
        """注入网络侧探测（由 DS 等组合根注册；DM 自身不依赖 DS）。"""
        cls._real_world_fetcher = fetcher

    def __init__(self, data_manager):
        """初始化日历服务。"""
        super().__init__(data_manager)
        self._trade_calendar = data_manager.get_table(
            BaseTableNames.TRADE_CALENDAR.value
        )

    @staticmethod
    def _calendar_model_ready(model: Any) -> bool:
        """缓存的 Model 是否还握着可用连接。DuckDB 让锁后 ``db`` 会被清掉或关掉。"""
        if model is None:
            return False
        db = getattr(model, "db", None)
        if db is None:
            return False
        initialized = getattr(db, "_initialized", None)
        if initialized is None:
            return True
        return bool(initialized)

    def _calendar_model(self):
        """取日历 Model；连接已释放时重新 ``get_table``，避免继续打到旧句柄。"""
        model = getattr(self, "_trade_calendar", None)
        if self._calendar_model_ready(model):
            return model
        getter = getattr(self.data_manager, "get_table", None)
        if not callable(getter):
            return model
        rebound = getter(BaseTableNames.TRADE_CALENDAR.value)
        if rebound is not None:
            self._trade_calendar = rebound
            return rebound
        return model

    def get_latest_completed_trading_date(
        self,
        *,
        as_of_date: Optional[str] = None,
    ) -> str:
        """
        最新已完成交易日（计算侧统一读入口）。

        有 ``assumed_latest_completed_trading_date`` 则直接用；否则
        DB 日历 → real-world → K 线 MAX → 猜测。``as_of_date`` 仅影响未配置 assumed 时的推导截止自然日。
        Renew 截止请用 ``renew_progress.sync_market_day``。
        """
        assumed = ProjectContext.config.get_assumed_latest_completed_trading_date()
        if assumed:
            if not CalendarService._assumed_latest_logged:
                CalendarService._assumed_latest_logged = True
                logger.info(
                    i('pin') + " latest completed trading date 使用 data.json assumed: %s",
                    assumed,
                )
            return assumed
        raw_date, _source = self._resolve_raw_latest_completed(as_of_date=as_of_date)
        return raw_date or ""

    def _resolve_raw_latest_completed(
        self, *, as_of_date: Optional[str] = None
    ) -> Tuple[str, str]:
        db_date = self._derive_completed_from_trade_calendar(as_of_date=as_of_date)
        if db_date:
            return db_date, "trade_calendar"

        try:
            rw_date = self.get_real_world_latest_completed_trading_date()
            if rw_date:
                return rw_date, "real_world"
        except Exception as exc:
            logger.warning("real-world latest completed 解析失败: %s", exc)

        kline_date = self._fallback_from_kline_max()
        if kline_date:
            logger.warning(
                "sys_data_trade_calendar 与 real-world 均不可用，使用 K 线 MAX 兜底: %s",
                kline_date,
            )
            return kline_date, "kline_max"

        guess = self._guess_latest_trading_date()
        return guess, "guess"

    @staticmethod
    def _regular_session_closed() -> bool:
        """今日常规竞价是否已收盘；未挂载市场时按 A 股 15:00 兜底。"""
        try:
            from core.modules.market_rules import MarketRules

            return bool(MarketRules.current().is_regular_session_closed())
        except Exception:
            from core.modules.market_rules.core.session_bars import (
                is_regular_session_closed,
            )

            return bool(is_regular_session_closed(None))

    def _derive_completed_from_trade_calendar(
        self, *, as_of_date: Optional[str] = None
    ) -> str:
        anchor = str(as_of_date or Utils.date.today()).strip()
        calendar = self._calendar_model()
        if not anchor or not calendar:
            return ""
        try:
            cal_market = _resolve_calendar_market()
            covered = str(
                calendar.load_db_latest_trading_date(
                    as_of_date=anchor, market=cal_market
                )
                or ""
            ).strip()
            # 表里的日历没有记到截止日，就不能用它当终点，否则会停在更早的开市日。
            if not covered or covered < anchor:
                return ""
            cal_max = str(
                calendar.load_db_latest_completed_trading_date(
                    as_of_date=anchor, market=cal_market
                )
                or ""
            ).strip()
            if not cal_max:
                return ""
            if cal_max == anchor:
                # 截止日就是今天且已收盘 → 今日已完成，勿再回退（否则周五收盘后
                # renew/严格扫描会卡在周四，周末再探测到周五就会误报未就绪）
                if anchor == Utils.date.today() and self._regular_session_closed():
                    return cal_max
                prev = str(
                    calendar.load_previous_open_date_before(
                        anchor, market=cal_market
                    )
                    or ""
                ).strip()
                if prev:
                    logger.debug(
                        "trade_calendar cal_max 等于 as_of=%s，保守回退至前一开市日 %s",
                        anchor,
                        prev,
                    )
                    return prev
                return ""
            return cal_max
        except Exception as exc:
            logger.debug("从 sys_data_trade_calendar 推导 latest completed 失败: %s", exc)
            return ""

    def _fallback_from_kline_max(self) -> str:
        try:
            kline_svc = getattr(getattr(self.data_manager, "service", None), "stock", None)
            if kline_svc is None:
                kline_svc = getattr(self.data_manager, "stock", None)
            if kline_svc is None:
                return ""
            loader = getattr(getattr(kline_svc, "kline", None), "load_latest_date", None)
            if loader is None:
                return ""
            return str(loader("daily") or "").strip()
        except Exception as exc:
            logger.debug("K 线 MAX 兜底失败: %s", exc)
            return ""

    def get_db_latest_completed_trading_date(
        self, *, as_of_date: Optional[str] = None
    ) -> str:
        """
        库内 ``sys_data_trade_calendar`` 原始最新开市日（``is_open=1``，``<= as_of``）。

        不含「当天未完成则回退」规则；业务读请用 ``get_latest_completed_trading_date()``。
        """
        calendar = self._calendar_model()
        if not calendar:
            return ""
        try:
            return str(
                calendar.load_db_latest_completed_trading_date(
                    as_of_date=as_of_date,
                    market=_resolve_calendar_market(),
                )
                or ""
            ).strip()
        except Exception as e:
            logger.debug("读取 sys_data_trade_calendar 最新开市日失败: %s", e)
            return ""

    def get_db_latest_trading_date(
        self,
        *,
        as_of_date: Optional[str] = None,
        is_open_only: bool = False,
    ) -> str:
        """
        库内 ``sys_data_trade_calendar`` 最新日历日。

        默认含开市与休市；``is_open_only=True`` 时等同 ``get_db_latest_completed_trading_date``。
        """
        if is_open_only:
            return self.get_db_latest_completed_trading_date(as_of_date=as_of_date)
        calendar = self._calendar_model()
        if not calendar:
            return ""
        try:
            return str(
                calendar.load_db_latest_trading_date(
                    as_of_date=as_of_date,
                    is_open_only=False,
                    market=_resolve_calendar_market(),
                )
                or ""
            ).strip()
        except Exception as e:
            logger.debug("读取 sys_data_trade_calendar 最新日历日失败: %s", e)
            return ""

    def load_open_dates(
        self,
        period_start: str,
        period_end: str,
        *,
        market: str = "",
    ) -> List[str]:
        """回测窗内开市日列表（``is_open=1``），``cal_date`` 升序 YYYYMMDD。

        空 ``market`` → ``MarketRules.resolve_calendar_market_id()``。
        """
        start = str(period_start or "").strip()
        end = str(period_end or "").strip()
        calendar = self._calendar_model()
        if not start or not end or not calendar:
            return []
        cal_market = _resolve_calendar_market(market)
        try:
            rows = calendar.load_range(
                start,
                end,
                market=cal_market,
                is_open=1,
            )
        except Exception as e:
            logger.debug("读取 sys_data_trade_calendar 开市日区间失败: %s", e)
            return []
        out: List[str] = []
        for row in rows or []:
            d = str((row or {}).get("cal_date") or "").strip()
            if d:
                out.append(d)
        return out

    def previous_open_date(self, before_date: str, *, market: str = "") -> str:
        """``before_date`` 之前最近一个开市日。日历里没有更早的开市日时返回空串。"""
        anchor = str(before_date or "").strip()
        calendar = self._calendar_model()
        if not anchor or not calendar:
            return ""
        try:
            return str(
                calendar.load_previous_open_date_before(
                    anchor,
                    market=_resolve_calendar_market(market),
                )
                or ""
            ).strip()
        except Exception as exc:
            logger.debug("读取前一开市日失败: %s", exc)
            return ""

    def get_next_trading_date(self, date: str, *, market: str = "") -> str:
        """``date`` 之后的下一个开市日（``sys_data_trade_calendar``，``is_open=1``）。

        空 ``market`` → ``MarketRules.resolve_calendar_market_id()``。
        """
        anchor = str(date or "").strip()
        if not anchor:
            raise ValueError("获取下一个交易日失败：日期为空")
        calendar = self._calendar_model()
        if not calendar:
            raise RuntimeError("sys_data_trade_calendar 未注册")
        cal_market = _resolve_calendar_market(market)
        nxt = str(
            calendar.load_next_open_date_after(anchor, market=cal_market)
            or ""
        ).strip()
        if not nxt:
            raise ValueError(f"sys_data_trade_calendar 中没有 {anchor} 之后的开市日")
        return nxt

    def get_real_world_latest_completed_trading_date(self) -> str:
        """
        真实世界最新已完成交易日（网络侧，不读 ``sys_data_trade_calendar``）。

        用于 Scanner 严格模式，以及 ``get_latest_completed_trading_date()`` 的 fallback。
        """
        today = Utils.date.today()

        # 1. 检查内存缓存（如果今天已请求过，直接返回）
        cached_date = self._get_cache_from_memory()
        if cached_date:
            return cached_date

        # 2. 检查数据库缓存
        db_cache_result = self._get_cache_from_db()
        if db_cache_result:
            cached_date, updated_at = db_cache_result
            
            # 如果缓存未过期（今天更新的），使用它
            if not self._is_cache_expired(updated_at):
                self._save_to_memory_cache(cached_date)
                return cached_date
        
        # 3. 缓存过期或不存在，从API获取（多fallback机制）
        new_trading_date, provider = self._fetch_with_fallback()
        
        # 4. 记录交易日变化（如果有）
        old_cached_date = self._get_cache_from_memory()
        if old_cached_date and new_trading_date != old_cached_date:
            logger.info(f"{i('calendar')} 交易日更新: {old_cached_date} -> {new_trading_date} (来源: {provider})")
        
        # 5. 更新缓存（内存 + 数据库）
        self._save_to_memory_cache(new_trading_date)
        self._save_to_db_cache(new_trading_date, today, provider)
        
        return new_trading_date

    def _get_cache_from_memory(self) -> Optional[str]:
        """
        从内存缓存中获取最新交易日（仅当今天已请求过时返回）
        
        Returns:
            缓存的交易日，如果今天未请求过或不存在返回 None
        """
        today = Utils.date.today()
        with self._memory_cache["lock"]:
            last_request_date = self._memory_cache["last_request_date"]
            last_trading_date = self._memory_cache["last_trading_date"]
            
            # 只有今天已请求过才返回缓存
            if last_request_date == today and last_trading_date:
                return last_trading_date
            return None

    def _get_cache_from_db(self) -> Optional[Tuple[str, str]]:
        """
        从数据库缓存中获取最新交易日（包含过期检查）
        
        Returns:
            Tuple[交易日（YYYYMMDD）, 更新时间（YYYYMMDD）]，如果缓存不存在或过期返回 None
        """
        try:
            cache_model = self.data_manager.get_table(BaseTableNames.CACHE_KV.value)
            cache_data = cache_model.load_by_key("latest_completed_trading_date")

            if not cache_data:
                return None

            # 优先从 json 字段读取，其次退回 text
            raw_value = cache_data.get("json") or cache_data.get("text")
            if not raw_value:
                return None

            # 解析缓存值（JSON 格式）
            try:
                if isinstance(raw_value, str):
                    cache_info = json.loads(raw_value)
                else:
                    cache_info = raw_value

                cached_date = cache_info.get("date")
                updated_at = cache_info.get("updated_at")

                if not cached_date or not updated_at:
                    return None

                # 返回日期和更新时间
                return (cached_date, updated_at)

            except (json.JSONDecodeError, KeyError) as e:
                logger.warning(f"解析数据库缓存失败: {e}")
                return None

        except Exception as e:
            logger.warning(f"读取数据库缓存失败: {e}")
            return None

    def _save_to_memory_cache(self, date: str):
        """
        保存最新交易日到内存缓存
        
        Args:
            date: 最新交易日（YYYYMMDD）
        """
        with self._memory_cache["lock"]:
            self._memory_cache["last_trading_date"] = date
            self._memory_cache["last_request_date"] = Utils.date.today()

    def _save_to_db_cache(self, date: str, updated_at: str, provider: str):
        """
        保存最新交易日到数据库缓存
        
        Args:
            date: 最新交易日（YYYYMMDD）
            updated_at: 更新时间（YYYYMMDD）
            provider: 数据来源（如 'akshare', 'guess'）
        """
        try:
            cache_model = self.data_manager.get_table(BaseTableNames.CACHE_KV.value)
            cache_model.save_by_key(
                "latest_completed_trading_date",
                json={
                    "date": date,
                    "updated_at": updated_at,
                    "provider": provider,
                },
            )
        except Exception as e:
            logger.warning(f"保存数据库缓存失败: {e}")

    def _is_cache_expired(self, updated_at: str) -> bool:
        """
        判断缓存是否过期
        
        Args:
            updated_at: 更新时间（YYYYMMDD）
            
        Returns:
            True 表示缓存已过期（不是今天更新的），False 表示缓存有效
        """
        return updated_at != Utils.date.today()

    def refresh(self) -> str:
        """
        强制刷新最新交易日（忽略所有缓存）
        
        Returns:
            最新交易日（YYYYMMDD）
        """
        today = Utils.date.today()
        
        logger.info(f"{i('ongoing')} 强制刷新最新交易日（忽略缓存）...")
        new_trading_date, provider = self._fetch_with_fallback()
        
        # 更新缓存
        self._save_to_memory_cache(new_trading_date)
        self._save_to_db_cache(new_trading_date, today, provider)
        
        return new_trading_date
    
    def get_cached_date(self) -> Optional[str]:
        """
        获取缓存的交易日（不触发 API 请求）
        
        优先从内存缓存获取，如果不存在则从数据库缓存获取（不检查过期）
        
        Returns:
            缓存的交易日，不存在返回 None
        """
        # 先尝试内存缓存
        cached_date = self._get_cache_from_memory()
        if cached_date:
            return cached_date
        
        # 再尝试数据库缓存（不检查过期）
        db_cache_result = self._get_cache_from_db()
        if db_cache_result:
            cached_date, _ = db_cache_result
            return cached_date
        
        return None
    
    def _fetch_with_fallback(self) -> Tuple[str, str]:
        """
        使用多 fallback 获取最新交易日。

        1. 已注册的 real-world fetcher（通常新浪 → 东财）
        2. 系统猜测（排除周末）
        """
        fetcher = CalendarService._real_world_fetcher
        if fetcher is not None:
            try:
                result = fetcher()
                if result:
                    date, provider = result
                    if date:
                        return str(date), str(provider or "network")
            except Exception as e:
                logger.warning(i('warning') + "  real-world fetcher 失败: %s", e)

        logger.warning(f"{i('warning')}  网络探测不可用或失败，使用系统猜测（排除周末）")
        return self._guess_latest_trading_date(), "guess"

    def _guess_latest_trading_date(self) -> str:
        """
        系统猜测最新交易日（最后兜底方案）
        
        从昨天开始往前找，排除周末（周六、周日）
        注意：此方法无法排除节假日，只能排除周末
        
        Returns:
            猜测的最新交易日（YYYYMMDD）
        """
        today = datetime.now()
        current = today - timedelta(days=1)  # 从昨天开始
        
        # 最多往前找7天（避免无限循环）
        max_days = 7
        for _ in range(max_days):
            # 排除周末（周六=5, 周日=6）
            weekday = current.weekday()
            if weekday < 5:  # 周一到周五（0-4）
                date_str = current.strftime('%Y%m%d')
                logger.warning(f"{i('warning')}  使用系统猜测的最新交易日: {date_str}（可能不准确，未排除节假日）")
                return date_str
            
            # 往前推一天
            current -= timedelta(days=1)
        
        # 如果7天内都没找到，返回昨天（虽然可能是周末）
        yesterday = (today - timedelta(days=1)).strftime('%Y%m%d')
        logger.warning(f"{i('warning')}  系统猜测失败，使用昨天: {yesterday}")
        return yesterday

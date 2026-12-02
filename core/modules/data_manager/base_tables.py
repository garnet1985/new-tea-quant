"""与 ``core/tables`` schema.name 对齐的 ``sys_*`` 表名枚举（叶模块，无反向依赖）。"""

from __future__ import annotations

from enum import Enum


class BaseTableNames(Enum):
    """运行时以 DataManager discovery 为准；本枚举供调用方避免散落字面量。"""

    # data
    STOCK_KLINES = "sys_data_stock_klines"
    STOCK_INTRADAY_KLINES = "sys_data_stock_intraday_klines"
    STOCK_INDICATORS = "sys_data_stock_indicators"
    STOCK_MONEYFLOW = "sys_data_stock_moneyflow"
    STOCK_LIST = "sys_data_stock_list"
    STOCK_ST_PERIODS = "sys_data_stock_st_periods"
    STOCK_HALT_PERIODS = "sys_data_stock_halt_periods"
    ADJ_FACTOR_EVENTS = "sys_data_adj_factor_events"
    CORPORATE_FINANCE = "sys_data_corporate_finance"
    TRADE_CALENDAR = "sys_data_trade_calendar"
    BOARDS = "sys_data_boards"
    MARKETS = "sys_data_markets"
    AREAS = "sys_data_areas"
    SW_INDUSTRY = "sys_data_sw_industry"
    SW_INDUSTRY_KLINE = "sys_data_sw_industry_kline"
    INDEX_LIST = "sys_data_index_list"
    INDEX_KLINES = "sys_data_index_klines"
    INDEX_WEIGHT = "sys_data_index_weight"
    TAG_DEFINITION = "sys_data_tag_definition"
    TAG_SCENARIO = "sys_data_tag_scenario"
    TAG_VALUE = "sys_data_tag_value"
    GDP = "sys_data_gdp"
    CPI = "sys_data_cpi"
    PPI = "sys_data_ppi"
    PMI = "sys_data_pmi"
    MONEY_SUPPLY = "sys_data_money_supply"
    SHIBOR = "sys_data_shibor"
    LPR = "sys_data_lpr"

    # maps
    MAP_STOCK_BOARD = "sys_map_stock_board"
    MAP_STOCK_MARKET = "sys_map_stock_market"
    MAP_STOCK_AREA = "sys_map_stock_area"
    MAP_SW_STOCK_INDUSTRY = "sys_map_sw_stock_industry"

    # meta / cache
    META_INFO = "sys_meta_info"
    META_DATA_RENEW_PROGRESS = "sys_meta_data_renew_progress"
    META_TAG_CALC_PROGRESS = "sys_meta_tag_calc_progress"
    CACHE_KV = "sys_cache_kv"


__all__ = ["BaseTableNames"]

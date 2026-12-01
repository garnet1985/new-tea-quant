"""
交易日历（sys_data_trade_calendar）。

全量自然日：每个 cal_date 一行，is_open 表示是否交易（0 休市 / 1 交易）。
多市场共用一张表；``market`` 为日历键（如 SSE / HKEX / NYSE），与
``MarketRules`` ``meta.calendar`` 对齐。A 股 pack 入库默认写 SSE
（与 Tushare trade_cal 一致）；查询侧空 market 不在此表偷默认，由
CalendarService / MarketRules.resolve_calendar_market_id 解析。
"""
schema = {
    "storage_domain": "data",  # 市场/宏观/股票主数据等（data 域）
    "update_key": "system_trade_calendar",
    "kind": "data",
    "name": "sys_data_trade_calendar",
    "primaryKey": ["market", "cal_date"],
    "fields": [
        {
            "name": "market",
            "type": "varchar",
            "length": 8,
            "isRequired": True,
            "nullable": False,
            "default": "SSE",
            "description": "日历键（SSE/HKEX/NYSE…）；列默认仅服务 A 股 pack 入库",
        },
        {
            "name": "cal_date",
            "type": "varchar",
            "length": 8,
            "isRequired": True,
            "nullable": False,
            "description": "日历日期 YYYYMMDD",
        },
        {
            "name": "is_open",
            "type": "tinyint",
            "isRequired": True,
            "nullable": False,
            "description": "是否交易 0=休市 1=交易",
        },
    ],
    "indexes": [
        {"name": "idx_market_open_date", "fields": ["market", "is_open", "cal_date"]},
    ],
}

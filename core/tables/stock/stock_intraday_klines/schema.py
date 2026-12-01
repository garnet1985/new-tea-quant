"""
股票亚日 K 线表（sys_data_stock_intraday_klines）。

与日/周/月表分离：时间主键为 bar_time（YYYYMMDDHHMM），供 8h/1m 等实验与回测。
"""
schema = {
    "storage_domain": "data",
    "update_key": "stock_stock_intraday_klines",
    "kind": "data",
    "name": "sys_data_stock_intraday_klines",
    "primaryKey": ["id", "term", "bar_time"],
    "fields": [
        {
            "name": "id",
            "type": "varchar",
            "length": 16,
            "isRequired": True,
            "nullable": False,
            "description": "股票代码 ts_code",
        },
        {
            "name": "bar_time",
            "type": "varchar",
            "length": 12,
            "isRequired": True,
            "nullable": False,
            "description": "K 线时间戳 YYYYMMDDHHMM",
        },
        {
            "name": "term",
            "type": "varchar",
            "length": 16,
            "isRequired": True,
            "nullable": False,
            "description": "周期：8h / 1m / 5m 等",
        },
        {
            "name": "open",
            "type": "float",
            "isRequired": True,
            "nullable": True,
            "description": "开盘价",
        },
        {
            "name": "close",
            "type": "float",
            "isRequired": True,
            "nullable": True,
            "description": "收盘价",
        },
        {
            "name": "high",
            "type": "float",
            "isRequired": True,
            "nullable": True,
            "description": "最高价",
        },
        {
            "name": "low",
            "type": "float",
            "isRequired": True,
            "nullable": True,
            "description": "最低价",
        },
        {
            "name": "pre_close",
            "type": "float",
            "isRequired": False,
            "nullable": True,
            "description": "昨收（可选）",
        },
        {
            "name": "volume",
            "type": "bigint",
            "isRequired": False,
            "nullable": True,
            "description": "成交量",
        },
        {
            "name": "amount",
            "type": "float",
            "isRequired": False,
            "nullable": True,
            "description": "成交额",
        },
    ],
    "indexes": [
        {"name": "idx_bar_time", "fields": ["bar_time"]},
        {"name": "idx_term_bar_time", "fields": ["term", "bar_time"]},
        {"name": "idx_id_bar_time", "fields": ["id", "bar_time"]},
    ],
}

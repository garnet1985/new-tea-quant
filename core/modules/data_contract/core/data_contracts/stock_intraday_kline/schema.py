"""亚日 K 流通 schema：硬消费 OHLC；时间字段为 bar_time。"""

schema = {
    "fields": [
        {
            "name": "bar_time",
            "type": "varchar",
            "length": 12,
            "isRequired": True,
            "nullable": False,
            "description": "K 线时间戳 YYYYMMDDHHMM",
        },
        {
            "name": "open",
            "type": "float",
            "isRequired": True,
            "nullable": True,
            "description": "开盘价",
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
            "name": "close",
            "type": "float",
            "isRequired": True,
            "nullable": True,
            "description": "收盘价",
        },
        {
            "name": "volume",
            "type": "bigint",
            "isRequired": False,
            "nullable": True,
            "description": "成交量",
        },
    ]
}

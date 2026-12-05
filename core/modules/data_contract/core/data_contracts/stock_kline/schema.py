"""流通契约松散 schema：回测 / 可交易性硬消费字段必填；多字段放过。

core（strategy SafeBarValue / Investment）按名读 OHLC、pre_close、volume。
"""

schema = {
    "fields": [
        {
            "name": "date",
            "type": "varchar",
            "length": 8,
            "isRequired": True,
            "nullable": False,
            "description": "交易日 YYYYMMDD",
        },
        {
            "name": "open",
            "type": "float",
            "isRequired": True,
            "nullable": True,
            "description": "开盘价（顶层前复权）",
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
            "name": "pre_close",
            "type": "float",
            "isRequired": True,
            "nullable": True,
            "description": "昨收（涨跌停基准；缺失时策略可回退到前一根 close）",
        },
        {
            "name": "volume",
            "type": "bigint",
            "isRequired": True,
            "nullable": True,
            "description": "成交量（流动性上限用 volume，不是 vol）",
        },
    ],
}

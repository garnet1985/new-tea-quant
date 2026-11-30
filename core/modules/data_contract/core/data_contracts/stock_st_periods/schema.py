"""流通契约松散 schema：ST 时段 → status_tags → 涨跌停幅度。

PER_ENTITY：stock_id 在外层 entity_keys，行内不重复。
"""

schema = {
    "fields": [
        {
            "name": "st_level",
            "type": "varchar",
            "length": 16,
            "isRequired": True,
            "nullable": False,
            "description": "ST / *ST 等级别",
        },
        {
            "name": "start_date",
            "type": "varchar",
            "length": 8,
            "isRequired": True,
            "nullable": False,
            "description": "区间起点 YYYYMMDD",
        },
        {
            "name": "end_date",
            "type": "varchar",
            "length": 8,
            "isRequired": False,
            "nullable": True,
            "description": "区间终点；空表示仍有效",
        },
    ],
}

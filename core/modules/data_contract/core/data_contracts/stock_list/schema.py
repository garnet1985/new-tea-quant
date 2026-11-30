"""流通契约松散 schema：股票池 / PIT 过滤硬消费字段。"""

schema = {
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
            "name": "name",
            "type": "varchar",
            "length": 255,
            "isRequired": True,
            "nullable": True,
            "description": "简称",
        },
        {
            "name": "list_status",
            "type": "varchar",
            "length": 1,
            "isRequired": True,
            "nullable": True,
            "description": "上市状态快照 L/D/P",
        },
        {
            "name": "list_date",
            "type": "varchar",
            "length": 8,
            "isRequired": True,
            "nullable": True,
            "description": "上市日 YYYYMMDD",
        },
        {
            "name": "delist_date",
            "type": "varchar",
            "length": 8,
            "isRequired": False,
            "nullable": True,
            "description": "退市日；未退市可空",
        },
    ],
}

"""流通契约松散 schema（与 tables field 同构）。"""

schema = {
    "fields": [
        {
            "name": "date",
            "type": "varchar",
            "length": 8,
            "isRequired": True,
            "nullable": False,
            "description": "交易日",
        },
        {
            "name": "stock_id",
            "type": "varchar",
            "length": 16,
            "isRequired": True,
            "nullable": False,
            "description": "成分股",
        },
    ],
}


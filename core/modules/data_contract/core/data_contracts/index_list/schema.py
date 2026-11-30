"""流通契约松散 schema（与 tables field 同构）。"""

schema = {
    "fields": [
        {
            "name": "id",
            "type": "varchar",
            "length": 16,
            "isRequired": True,
            "nullable": False,
            "description": "指数代码",
        },
    ],
}


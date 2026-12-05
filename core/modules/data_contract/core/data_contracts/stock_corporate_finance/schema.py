"""流通契约松散 schema（与 tables field 同构）。"""

schema = {
    "fields": [
        {
            "name": "quarter",
            "type": "varchar",
            "length": 8,
            "isRequired": True,
            "nullable": False,
            "description": "报告期季度",
        },
    ],
}


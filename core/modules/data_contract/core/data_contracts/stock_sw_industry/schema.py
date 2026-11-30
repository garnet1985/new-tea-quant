"""流通契约松散 schema（与 tables field 同构）。"""

schema = {
    "fields": [
        {
            "name": "l1_code",
            "type": "varchar",
            "length": 16,
            "isRequired": True,
            "nullable": True,
            "description": "一级行业",
        },
        {
            "name": "l2_code",
            "type": "varchar",
            "length": 16,
            "isRequired": True,
            "nullable": True,
            "description": "二级行业",
        },
        {
            "name": "l3_code",
            "type": "varchar",
            "length": 16,
            "isRequired": True,
            "nullable": True,
            "description": "三级行业",
        },
    ],
}


"""流通契约松散 schema（与 tables field 同构）。"""

schema = {
    "fields": [
        {
            "name": "tag_definition_id",
            "type": "varchar",
            "length": 64,
            "isRequired": True,
            "nullable": False,
            "description": "标签定义",
        },
        {
            "name": "as_of_date",
            "type": "varchar",
            "length": 8,
            "isRequired": True,
            "nullable": False,
            "description": "时点",
        },
    ],
}


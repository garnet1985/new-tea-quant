"""流通契约松散 schema：行业过滤维表。"""

schema = {
    "fields": [
        {
            "name": "id",
            "type": "varchar",
            "length": 16,
            "isRequired": True,
            "nullable": False,
            "description": "行业代码",
        },
        {
            "name": "name",
            "type": "varchar",
            "length": 255,
            "isRequired": True,
            "nullable": True,
            "description": "行业名称",
        },
        {
            "name": "level",
            "type": "int",
            "isRequired": True,
            "nullable": True,
            "description": "层级 1/2/3",
        },
    ],
}

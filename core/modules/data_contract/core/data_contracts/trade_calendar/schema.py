"""流通契约松散 schema：BE timeline 开市日序列。"""

schema = {
    "fields": [
        {
            "name": "date",
            "type": "varchar",
            "length": 8,
            "isRequired": True,
            "nullable": False,
            "description": "日历日 YYYYMMDD（对应表 cal_date）",
        },
        {
            "name": "is_open",
            "type": "boolean",
            "isRequired": True,
            "nullable": False,
            "description": "是否开市（契约 payload 用 bool；表存储可为 0/1）",
        },
    ],
}

"""
股票停牌 / 暂停交易时段表（sys_data_stock_halt_periods）。

每行表示某只股票在某段日期不可交易（临时停牌等）。
主键 (stock_id, start_date)；end_date 为空表示仍停牌。
与 list_status=P（暂停上市快照）不同：本表按日 PIT。
"""
schema = {
    "storage_domain": "data",
    "update_key": "stock_stock_halt_periods",
    "kind": "data",
    "name": "sys_data_stock_halt_periods",
    "primaryKey": ["stock_id", "start_date"],
    "fields": [
        {
            "name": "stock_id",
            "type": "varchar",
            "length": 16,
            "isRequired": True,
            "nullable": False,
            "description": "TS 代码 ts_code",
        },
        {
            "name": "start_date",
            "type": "varchar",
            "length": 8,
            "isRequired": True,
            "nullable": False,
            "description": "停牌起点 YYYYMMDD（含）",
        },
        {
            "name": "end_date",
            "type": "varchar",
            "length": 8,
            "isRequired": False,
            "nullable": True,
            "description": "停牌终点 YYYYMMDD（含）；空=仍停牌",
        },
        {
            "name": "halt_type",
            "type": "varchar",
            "length": 32,
            "isRequired": False,
            "nullable": True,
            "description": "停牌类型（可选，如 suspend / investigating）",
        },
        {
            "name": "reason",
            "type": "varchar",
            "length": 255,
            "isRequired": False,
            "nullable": True,
            "description": "原因说明",
        },
        {
            "name": "ann_date",
            "type": "varchar",
            "length": 8,
            "isRequired": False,
            "nullable": True,
            "description": "公告日（元数据）",
        },
        {
            "name": "source",
            "type": "varchar",
            "length": 32,
            "isRequired": True,
            "nullable": True,
            "default": "manual",
            "description": "数据来源",
        },
        {
            "name": "last_update",
            "type": "datetime",
            "isRequired": True,
            "nullable": True,
            "description": "本行最后同步时间",
        },
    ],
    "indexes": [
        {"name": "idx_stock_id", "fields": ["stock_id"]},
        {"name": "idx_start_end", "fields": ["start_date", "end_date"]},
    ],
}

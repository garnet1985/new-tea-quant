"""
股票列表（sys_data_stock_list）：证券主表，存 L/D/P 全量及 PIT 日期字段。

维度属性由定义表 + 映射表维护（stock_list renew 时写入）：
- 行业：sys_data_sw_industry + sys_map_sw_stock_industry（申万 2021，由 sw_industry 数据源写入）
- 板块：sys_data_boards + sys_map_stock_board（Tushare market）
- 交易所：sys_data_markets + sys_map_stock_market（Tushare exchange）
- 地域：sys_data_areas + sys_map_stock_area（Tushare area）

时点回测：list_date、delist_date；list_status 为同步快照（L/D/P）。

主键 id nullable=false；其余 nullable=true。
"""
schema = {
    "storage_domain": "data",  # 市场/宏观/股票主数据等（data 域）
    "update_key": "stock_stock_list",
    "kind": "data",
    "name": "sys_data_stock_list",
    "primaryKey": "id",
    "fields": [
        {
            "name": "id",
            "type": "varchar",
            "length": 16,
            "isRequired": True,
            "nullable": False,
            "description": "TS 代码 ts_code（含后缀，如 000001.SZ）",
        },
        {
            "name": "name",
            "type": "varchar",
            "length": 255,
            "isRequired": True,
            "nullable": True,
            "description": "股票简称",
        },
        {
            "name": "list_status",
            "type": "varchar",
            "length": 1,
            "isRequired": True,
            "nullable": True,
            "description": "上市状态快照：L上市 D退市 P暂停上市",
        },
        {
            "name": "list_date",
            "type": "varchar",
            "length": 8,
            "isRequired": True,
            "nullable": True,
            "description": "上市日期 YYYYMMDD",
        },
        {
            "name": "delist_date",
            "type": "varchar",
            "length": 8,
            "isRequired": False,
            "nullable": True,
            "description": "退市日期 YYYYMMDD，未退市为空",
        },
        {
            "name": "board_lot",
            "type": "int",
            "isRequired": False,
            "nullable": True,
            "description": "每手股数（港股等标的级手数；A 股可空，由 market_rules 板块规则兜底）",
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
        {"name": "idx_list_status", "fields": ["list_status"]},
        {"name": "idx_list_date", "fields": ["list_date"]},
        {"name": "idx_delist_date", "fields": ["delist_date"]},
        {"name": "idx_list_delist_date", "fields": ["list_date", "delist_date"]},
    ],
}

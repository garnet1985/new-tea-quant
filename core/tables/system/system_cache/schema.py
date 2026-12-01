"""
sys_cache_kv 表结构定义（Python，变量名 schema）

系统缓存：key-value；``text`` 与 ``json`` 两列并存（按写入方选用）。
与 sys_meta_info 区分：meta_info 偏元数据 JSON。二者均有 created_at、last_updated。
主键 key nullable=false；其余 nullable=true。
"""
schema = {
    "storage_domain": "data",  # 市场/宏观/股票主数据等（data 域）
    "update_key": "system_system_cache",
    "kind": "cache",
    "name": "sys_cache_kv",
    "primaryKey": "key",
    # 旧 lab 库可能无 PK；补 UNIQUE 索引以便 ON CONFLICT
    "indexes": [
        {"name": "uk_key", "fields": ["key"], "unique": True},
    ],
    "fields": [
        {
            "name": "key",
            "type": "varchar",
            "length": 100,
            "isRequired": True,
            "nullable": False,
        },
        {
            "name": "text",
            "type": "text",
            "isRequired": True,
            "nullable": True,
            "description": "缓存值，文本格式",
        },
        {
            "name": "json",
            "type": "json",
            "isRequired": True,
            "nullable": True,
            "description": "缓存值，JSON 格式",
        },
        {
            "name": "created_at",
            "type": "datetime",
            "isRequired": True,
            "nullable": True,
            "description": "创建时间",
        },
        {
            "name": "last_updated",
            "type": "datetime",
            "isRequired": True,
            "nullable": True,
            "description": "最后更新时间",
        },
    ],
}

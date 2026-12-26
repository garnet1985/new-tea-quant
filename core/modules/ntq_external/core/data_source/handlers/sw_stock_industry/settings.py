"""从官网续传 sys_map_sw_stock_industry。更新方式与原来的 sw_stock_industry 相同，接口换成 ntq。"""

settings = {
    "table": 'sys_map_sw_stock_industry',
    "needs_stock_grouping": False,
    "renew": {
        'type': 'refresh',
        'update_every': {
            'unit': 'day',
            'length': 1,
        },
    },
    "apis": {
        "sync": {
            "provider_name": "ntq",
            "method": "sync",
        },
    },
}

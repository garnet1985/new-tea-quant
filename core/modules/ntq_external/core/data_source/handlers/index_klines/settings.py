"""从官网续传 sys_data_index_klines。更新方式与原来的 index_klines 相同，接口换成 ntq。"""

from core.infra.utils import Utils

settings = {
    "table": 'sys_data_index_klines',
    "needs_stock_grouping": False,
    "renew": {
        'type': 'incremental',
        'update_every': {
            'unit': 'day',
            'length': 1,
        },
        'last_update_info': {
            'date_field': 'date',
            'date_format': Utils.date.PERIOD_DAY,
        },
    },
    "apis": {
        "sync": {
            "provider_name": "ntq",
            "method": "sync",
        },
    },
}

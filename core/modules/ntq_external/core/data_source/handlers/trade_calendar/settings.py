"""从官网续传 sys_data_trade_calendar。更新方式与原来的 trade_calendar 相同，接口换成 ntq。"""

from core.infra.utils import Utils

settings = {
    "table": 'sys_data_trade_calendar',
    "needs_stock_grouping": False,
    "renew": {
        'type': 'refresh',
        'update_every': {
            'unit': 'day',
            'length': 1,
        },
        'date_format': Utils.date.PERIOD_DAY,
    },
    "apis": {
        "sync": {
            "provider_name": "ntq",
            "method": "sync",
        },
    },
}

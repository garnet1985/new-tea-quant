"""从官网续传 sys_data_stock_klines。日线、周线、月线各自记进度，请求仍一次拉回三个周期。"""

from core.infra.utils import Utils

settings = {
    "table": "sys_data_stock_klines",
    "needs_stock_grouping": True,
    "renew": {
        "type": "incremental",
        "update_every": {
            "unit": "day",
            "length": 1,
        },
        "last_update_info": {
            "date_field": "date",
            "date_format": Utils.date.PERIOD_DAY,
        },
        "job_execution": {
            "list": "stock_list",
            "keys": ["id", "term"],
            "terms": ["daily", "weekly", "monthly"],
        },
    },
    "apis": {
        "sync": {
            "provider_name": "ntq",
            "method": "sync",
            "params_mapping": {"id": "id"},
        },
    },
}

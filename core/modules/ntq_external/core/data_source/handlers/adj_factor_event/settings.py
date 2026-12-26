"""从官网续传 sys_data_adj_factor_events。

rolling 近 3 年：每次续传重拉窗口内事件，避免「旧 event_date、新入库」被
incremental（last_update 水位）漏掉。``last_update`` 仍表示上次检查戳；
窗口内会回到 now-3y 起按 event_date 拉取。
"""

from core.infra.utils import Utils

# 约 3 个自然年；与官网复权 cache 窗对齐的量级（条数轻，按年分片由 ntq sync 处理）
_ADJ_FACTOR_ROLLING_DAYS = 365 * 3

settings = {
    "table": 'sys_data_adj_factor_events',
    "needs_stock_grouping": True,
    "renew": {
        'type': 'rolling',
        'update_every': {
            'unit': 'day',
            'length': 1,
        },
        'rolling': {
            'unit': Utils.date.PERIOD_DAY,
            'length': _ADJ_FACTOR_ROLLING_DAYS,
        },
        'last_update_info': {
            'date_field': 'last_update',
            'date_format': Utils.date.PERIOD_DAY,
        },
        'job_execution': {
            'list': 'stock_list',
            'key': 'id',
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

"""从官网续传 sys_data_adj_factor_events。

rolling 覆盖足够长的事件史：每次续传重拉窗口内事件，避免「旧 event_date、新入库」
或远端修正旧锚点被 incremental（last_update 水位）漏掉。``last_update`` 仍表示上次检查戳。
"""

from core.infra.utils import Utils

# 覆盖上市以来的事件修正；条数轻，超官网单批窗口时由 ntq sync 按日切分
_ADJ_FACTOR_ROLLING_DAYS = 365 * 40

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

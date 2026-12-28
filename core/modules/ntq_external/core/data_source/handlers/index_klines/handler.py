"""指数 K 线。从官网续传，更新方式在 settings.py。"""

from core.modules.data_source.contracts import DataSourceHooks


class IndexKlinesHooks(DataSourceHooks):
    """绑定表 sys_data_index_klines。"""

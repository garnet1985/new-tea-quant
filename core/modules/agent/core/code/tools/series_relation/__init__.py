"""Agent 序列关系工具。写作公开入口是 series_ops；list/describe 仍独立公开。

create/write/validate/run 助手不从包根导出，避免盖住同名子模块。
"""

from core.modules.agent.core.code.tools.series_relation.inspect_series_relation import (
    describe_series_relation,
    list_series_relations,
)

__all__ = [
    "list_series_relations",
    "describe_series_relation",
]

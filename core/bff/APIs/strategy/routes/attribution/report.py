"""读取已落盘的归因战役报告（委托 Strategy 门面）。"""

from __future__ import annotations

from typing import Any, Dict

from core.modules.strategy import Strategy


class AttributeReportReader:
    """按策略、层和组号组装报告响应。"""

    @classmethod
    def build(
        cls,
        *,
        strategy_name: str,
        normalized_step: str,
        group_id: str,
    ) -> Dict[str, Any]:
        return Strategy.load_attribution_report(
            strategy_name=strategy_name,
            normalized_step=normalized_step,
            group_id=group_id,
        )


__all__ = ["AttributeReportReader"]

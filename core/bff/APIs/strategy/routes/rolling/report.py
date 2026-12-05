"""读取当前主 version 的滚动对照报告。"""

from __future__ import annotations

from typing import Any, Dict

from core.modules.strategy import Strategy


class RollingReportReader:
    """从主 version 的 ``rolling/report.json`` 读报告（经 Strategy Facade）。"""

    @classmethod
    def build(cls, *, strategy_name: str) -> Dict[str, Any]:
        """返回已落盘的滚动报告。"""
        out = Strategy.read_rolling_report(key=strategy_name)
        if not out.get("ok"):
            raise FileNotFoundError(str(out.get("error") or "滚动报告无法读取"))
        payload = dict(out.get("report") or {})
        payload["report_path"] = str(out.get("path") or "")
        return payload


__all__ = ["RollingReportReader"]

"""Tag Loader — 直读 tag scenario / value（不经 TagDataService）。"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Sequence

from core.infra.utils import Utils
from core.modules.data_contract.core.base.base_loader import BaseDataContractLoader
from core.modules.data_contract.core.data_contracts import _tag_io as tag_io


class TagLoader(BaseDataContractLoader):
    """
    统一 tag 数据 loader：DataKey 恒为 `tag`，通过 scenario 区分业务场景。

    约定：
    - 必须能解析出 scenario（tag_scenario / scenario_name 或 scenario_id）
    - 必须提供实体（entity_id / stock_id / id）
    - 时间窗口语义与 stock kline loader 对齐（start/end/amount/direction/include_boundary）
    """

    @staticmethod
    def _has_scenario_input(params: Mapping[str, Any]) -> bool:
        for key in ("tag_scenario", "scenario_name"):
            v = params.get(key)
            if v is not None and str(v).strip() != "":
                return True
        if params.get("scenario_id") is not None:
            return True
        return False

    def load(self, params: Mapping[str, Any]) -> Any:
        entity_id = params.get("entity_id") or params.get("stock_id") or params.get("id")
        if not entity_id:
            raise ValueError(
                "加载 tag 失败：缺少实体标识（请在 params 中提供 entity_id / stock_id / id）"
            )
        entity_id = str(entity_id).strip()

        if not self._has_scenario_input(params):
            raise ValueError(
                "加载 tag 失败：缺少 scenario 标识（请在 params 中提供 "
                "tag_scenario / scenario_name，或提供 scenario_id）"
            )

        scenario_name = tag_io.resolve_scenario_name(params)

        time_field = "as_of_date"
        start = (
            Utils.date.normalize_str(params.get("start"))
            if params.get("start") is not None
            else None
        )
        end = (
            Utils.date.normalize_str(params.get("end"))
            if params.get("end") is not None
            else None
        )
        amount = params.get("amount")
        direction = int(params.get("direction", -1))
        include_boundary = bool(params.get("include_boundary", True))

        if amount is not None:
            if not isinstance(amount, int):
                raise TypeError("加载 tag 失败：amount 必须是 int")
            if amount < 1:
                raise ValueError("加载 tag 失败：amount 必须 >= 1")
        if direction not in (-1, 1):
            raise ValueError("加载 tag 失败：direction 只能是 -1 或 1")
        if start is None and end is not None:
            raise ValueError("加载 tag 失败：仅传 end 无效，需同时传 start")
        if end is not None and amount is not None:
            raise ValueError("加载 tag 失败：end 与 amount 不能同时传入")

        def _fetch(q_start: str, q_end: str) -> List[Dict[str, Any]]:
            return tag_io.load_values_for_entity(
                entity_id=entity_id,
                scenario_name=scenario_name,
                start_date=q_start,
                end_date=q_end,
            )

        if start is None and end is None and amount is None:
            return _fetch(
                Utils.date.get_query_date_range_min(), Utils.date.QUERY_DATE_RANGE_MAX
            )

        if start is not None and end is not None:
            left, right = (start, end) if start <= end else (end, start)
            rows = _fetch(left, right)
            return self.drop_boundary_rows(
                rows,
                start=left,
                end=right,
                include_boundary=include_boundary,
                time_field=time_field,
            )

        if start is None:
            raise ValueError(
                "加载 tag 失败：仅传 amount/direction 无效，需同时传 start"
            )

        normalized_amount = amount if amount is not None else 1
        if direction == -1:
            rows = _fetch(Utils.date.get_query_date_range_min(), start)
            rows = self.drop_boundary_rows(
                rows,
                start=None,
                end=start,
                include_boundary=include_boundary,
                time_field=time_field,
            )
            return rows[-normalized_amount:]

        rows = _fetch(start, Utils.date.QUERY_DATE_RANGE_MAX)
        rows = self.drop_boundary_rows(
            rows,
            start=start,
            end=None,
            include_boundary=include_boundary,
            time_field=time_field,
        )
        return rows[:normalized_amount]

    def load_batch(
        self,
        entity_ids: Sequence[str],
        params: Mapping[str, Any],
    ) -> Mapping[str, Any]:
        ids = [str(x).strip() for x in entity_ids if str(x).strip()]
        if not ids:
            return {}

        if not self._has_scenario_input(params):
            raise ValueError(
                "批量加载 tag 失败：缺少 scenario 标识（请在 params 中提供 "
                "tag_scenario / scenario_name，或提供 scenario_id）"
            )

        scenario_name = tag_io.resolve_scenario_name(params)

        start = (
            Utils.date.normalize_str(params.get("start"))
            if params.get("start") is not None
            else None
        )
        end = (
            Utils.date.normalize_str(params.get("end"))
            if params.get("end") is not None
            else None
        )

        q_start = start or Utils.date.get_query_date_range_min()
        q_end = end or Utils.date.QUERY_DATE_RANGE_MAX

        return tag_io.load_values_for_entities_batch(
            entity_ids=ids,
            scenario_name=scenario_name,
            start_date=q_start,
            end_date=q_end,
        )

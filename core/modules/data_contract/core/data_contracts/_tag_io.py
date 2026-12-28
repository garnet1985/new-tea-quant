"""Tag 契约读路径（scenario / value JOIN）；供 tag loader 使用，不经 TagDataService。"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Mapping, Optional, Sequence

from core.infra.db.contracts import DatabaseManager
from core.modules.data_contract.core.data_contracts._table_io import system_table
from core.modules.data_manager.base_tables import BaseTableNames

logger = logging.getLogger(__name__)

_TAG_VALUE_TABLE = BaseTableNames.TAG_VALUE.value


def load_scenario(scenario_name: str) -> Optional[Dict[str, Any]]:
    """按 path name 或 meta.key 解析 scenario 行。"""
    needle = str(scenario_name or "").strip()
    if not needle:
        return None
    model = system_table(BaseTableNames.TAG_SCENARIO.value)
    if not model:
        return None
    row = model.load_by_name(needle) if hasattr(model, "load_by_name") else None
    if row:
        return row
    if hasattr(model, "load_by_key"):
        return model.load_by_key(needle)
    return None


def list_scenarios(scenario_name: str | None = None) -> List[Dict[str, Any]]:
    if scenario_name:
        scenario = load_scenario(scenario_name)
        return [scenario] if scenario else []
    model = system_table(BaseTableNames.TAG_SCENARIO.value)
    if not model:
        return []
    return list(model.load("1=1", order_by="id ASC") or [])


def resolve_scenario_name(params: Mapping[str, Any]) -> str:
    """优先级：tag_scenario / scenario_name > scenario_id。"""
    raw = params.get("tag_scenario") or params.get("scenario_name")
    scenario_id = params.get("scenario_id")

    if raw is not None and str(raw).strip() != "":
        raw_s = str(raw).strip()
        if raw_s.isdigit():
            row = next(
                (x for x in list_scenarios() if x.get("id") == int(raw_s)),
                None,
            )
            if not row or not row.get("name"):
                raise ValueError(f"加载 tag 失败：未找到 scenario id={raw_s}")
            return str(row["name"])
        return raw_s

    if scenario_id is not None:
        row = next(
            (x for x in list_scenarios() if x.get("id") == int(scenario_id)),
            None,
        )
        if not row or not row.get("name"):
            raise ValueError(f"加载 tag 失败：未找到 scenario_id={scenario_id!r}")
        return str(row["name"])

    raise ValueError(
        "加载 tag 失败：缺少 scenario 标识（请在 params 中提供 "
        "tag_scenario / scenario_name，或提供 scenario_id）"
    )


def _db() -> Any:
    return DatabaseManager.get_default(auto_init=True)


def load_values_for_entity(
    *,
    entity_id: str,
    scenario_name: str,
    start_date: str,
    end_date: str,
) -> List[Dict[str, Any]]:
    scenario = load_scenario(scenario_name)
    if not scenario:
        logger.warning("load_values_for_entity: scenario 不存在: %s", scenario_name)
        return []
    scenario_id = scenario.get("id")
    if not scenario_id:
        logger.warning("load_values_for_entity: scenario 缺少 id: %s", scenario)
        return []

    try:
        sql = """
            SELECT
                tv.entity_id,
                tv.tag_definition_id,
                tv.as_of_date,
                tv.start_date,
                tv.end_date,
                tv.json_value,
                td.name AS tag_name,
                td.display_name AS tag_display_name,
                td.scenario_id,
                sc.attach_to_data_key AS attach_to_data_key
            FROM sys_data_tag_value tv
            INNER JOIN sys_data_tag_definition td
                ON tv.tag_definition_id = td.id
            INNER JOIN sys_data_tag_scenario sc
                ON td.scenario_id = sc.id
            WHERE
                tv.entity_id = %s
                AND td.scenario_id = %s
                AND tv.as_of_date >= %s
                AND tv.as_of_date <= %s
            ORDER BY tv.as_of_date ASC, td.name ASC
        """
        params = (entity_id, scenario_id, start_date, end_date)
        return (
            _db().execute_sync_query_for_table(_TAG_VALUE_TABLE, sql, params) or []
        )
    except Exception as e:
        logger.error(
            "加载实体 Tag 数据失败: entity_id=%s, scenario_name=%s, "
            "date_range=%s-%s, error=%s",
            entity_id,
            scenario_name,
            start_date,
            end_date,
            e,
        )
        return []


def load_values_for_entities_batch(
    *,
    entity_ids: Sequence[str],
    scenario_name: str,
    start_date: str,
    end_date: str,
) -> Dict[str, List[Dict[str, Any]]]:
    ids = [str(x).strip() for x in entity_ids if str(x).strip()]
    if not ids:
        return {}

    scenario = load_scenario(scenario_name)
    empty = {eid: [] for eid in ids}
    if not scenario:
        logger.warning(
            "load_values_for_entities_batch: scenario 不存在: %s", scenario_name
        )
        return empty
    scenario_id = scenario.get("id")
    if not scenario_id:
        logger.warning(
            "load_values_for_entities_batch: scenario 缺少 id: %s", scenario
        )
        return empty

    try:
        placeholders = ",".join(["%s"] * len(ids))
        sql = f"""
            SELECT
                tv.entity_id,
                tv.tag_definition_id,
                tv.as_of_date,
                tv.start_date,
                tv.end_date,
                tv.json_value,
                td.name AS tag_name,
                td.display_name AS tag_display_name,
                td.scenario_id,
                sc.attach_to_data_key AS attach_to_data_key
            FROM sys_data_tag_value tv
            INNER JOIN sys_data_tag_definition td
                ON tv.tag_definition_id = td.id
            INNER JOIN sys_data_tag_scenario sc
                ON td.scenario_id = sc.id
            WHERE
                tv.entity_id IN ({placeholders})
                AND td.scenario_id = %s
                AND tv.as_of_date >= %s
                AND tv.as_of_date <= %s
            ORDER BY tv.entity_id ASC, tv.as_of_date ASC, td.name ASC
        """
        params = list(ids) + [scenario_id, start_date, end_date]
        all_results = _db().execute_sync_query_for_table(
            _TAG_VALUE_TABLE, sql, tuple(params)
        )
        result: Dict[str, List[Dict[str, Any]]] = {eid: [] for eid in ids}
        for row in all_results or []:
            eid = row.get("entity_id", "")
            if eid in result:
                result[eid].append(row)
        return result
    except Exception as e:
        logger.error(
            "批量加载实体 Tag 数据失败: entity_count=%s, scenario_name=%s, "
            "date_range=%s-%s, error=%s",
            len(ids),
            scenario_name,
            start_date,
            end_date,
            e,
        )
        return empty


__all__ = [
    "list_scenarios",
    "load_scenario",
    "load_values_for_entities_batch",
    "load_values_for_entity",
    "resolve_scenario_name",
]

"""按清单执行已实现的工具。"""

from __future__ import annotations

from typing import Any, Callable, Dict

from core.modules.agent.contracts import AgentError
from core.modules.agent.core.code.tools.tool_catalog import ToolCatalog
from core.modules.agent.core.code.tools.strategy.jobs import start_strategy_job
from core.modules.agent.core.code.tools.strategy.ops import strategy_ops
from core.modules.agent.core.code.tools.strategy.reports import read_report
from core.modules.agent.core.code.tools.strategy.check_scan_readiness import (
    check_scan_readiness,
)
from core.modules.agent.core.code.tools.strategy.read_reports import (
    list_strategy_summaries,
    read_progress,
)
from core.modules.agent.core.code.tools.tag.ops import tag_ops
from core.modules.agent.core.code.tools.tag.read_reports import (
    list_tag_summaries,
)
from core.modules.agent.core.code.tools.data.describe_data_contract import (
    describe_data_contract,
)
from core.modules.agent.core.code.tools.data.ext_ops import data_ext_ops
from core.modules.agent.core.code.tools.data.inspect_data import (
    check_data_freshness,
    describe_data_table,
    list_data_contract_keys,
    list_data_sources,
    list_data_tables,
    list_indicators,
    list_stock_pool_dimensions,
)
from core.modules.agent.core.code.tools.data.renew import (
    read_renew_progress,
    start_data_renew,
)
from core.modules.agent.core.code.tools.series_relation.inspect_series_relation import (
    describe_series_relation,
    list_series_relations,
)
from core.modules.agent.core.code.tools.series_relation.ops import series_ops
from core.modules.agent.core.code.tools.post_process.inspect_post_process import (
    describe_post_process_adapter,
    describe_post_process_processor,
    list_post_process_adapters,
    list_post_process_processors,
)
from core.modules.agent.core.code.tools.post_process.ops import post_process_ops
from core.modules.agent.core.code.tools.general.calculator_tool import calculator
from core.modules.agent.core.code.tools.general.cancel_job_tool import cancel_job
from core.modules.agent.core.code.tools.general.duckdb_file_locks_tool import (
    duckdb_file_locks,
)
from core.modules.agent.core.code.tools.general.module_manager_tools import (
    list_custom_modules,
    preview_disable_module,
    set_module_enabled,
)
from core.modules.agent.core.code.tools.general.market_rules_tool import (
    describe_market,
    list_markets,
)
from core.modules.agent.core.code.tools.strategy.package_tools import (
    export_strategy_package,
    import_strategy_package,
)
from core.modules.agent.core.code.tools.strategy.report_detail_tools import (
    list_strategy_entities,
)
from core.modules.agent.core.code.tools.strategy.retention_tools import (
    delete_strategy_version,
    prune_strategy_scans,
)
from core.modules.agent.core.code.tools.data.preview_stock_filter import (
    preview_stock_filter,
)
from core.modules.agent.core.code.tools.general.work_handoff import (
    complete_work_handoff_tool,
    handoff_work,
)
from core.modules.agent.core.code.tools.general.fs_tools import (
    list_dir,
    read_file,
    search_files,
)
from core.modules.agent.core.code.tools.general.python_snippet_tool import (
    run_python_snippet,
)
from core.modules.agent.core.code.tools.general.read_url_tool import read_url
from core.modules.agent.core.code.tools.general.trading_calendar_tool import (
    trading_calendar,
)
from core.modules.agent.core.code.tools.general.web_search_tool import web_search
from core.modules.agent.core.code.tools.general.knowledge_search_tool import (
    search_knowledge,
)
from core.modules.agent.core.code.tools.general.settings_field_tool import (
    lookup_settings_field,
)
from core.modules.agent.core.code.tools.general.version_tool import (
    lookup_product_version,
)
from core.modules.agent.core.code.tools.data.preview_data import preview_data_rows
from core.modules.agent.core.code.tools.data.spot_quote import get_spot_quote

_HANDLERS: Dict[str, Callable[[Dict[str, Any]], Dict[str, Any]]] = {
    "web_search": web_search,
    "read_url": read_url,
    "search_knowledge": search_knowledge,
    "lookup_settings_field": lookup_settings_field,
    "lookup_product_version": lookup_product_version,
    "list_dir": list_dir,
    "search_files": search_files,
    "read_file": read_file,
    "calculator": calculator,
    "handoff_work": handoff_work,
    "complete_work_handoff": complete_work_handoff_tool,
    "duckdb_file_locks": duckdb_file_locks,
    "preview_data_rows": preview_data_rows,
    "get_spot_quote": get_spot_quote,
    "trading_calendar": trading_calendar,
    "run_python_snippet": run_python_snippet,
    "strategy_ops": strategy_ops,
    "check_scan_readiness": check_scan_readiness,
    "start_strategy_job": start_strategy_job,
    "read_progress": read_progress,
    "cancel_job": cancel_job,
    "export_strategy_package": export_strategy_package,
    "import_strategy_package": import_strategy_package,
    "list_custom_modules": list_custom_modules,
    "preview_disable_module": preview_disable_module,
    "set_module_enabled": set_module_enabled,
    "list_strategy_summaries": list_strategy_summaries,
    "read_report": read_report,
    "list_strategy_entities": list_strategy_entities,
    "delete_strategy_version": delete_strategy_version,
    "prune_strategy_scans": prune_strategy_scans,
    "list_markets": list_markets,
    "describe_market": describe_market,
    "tag_ops": tag_ops,
    "list_tag_summaries": list_tag_summaries,
    "list_data_tables": list_data_tables,
    "describe_data_table": describe_data_table,
    "list_data_contract_keys": list_data_contract_keys,
    "list_data_sources": list_data_sources,
    "check_data_freshness": check_data_freshness,
    "list_indicators": list_indicators,
    "list_stock_pool_dimensions": list_stock_pool_dimensions,
    "preview_stock_filter": preview_stock_filter,
    "start_data_renew": start_data_renew,
    "read_renew_progress": read_renew_progress,
    "data_ext_ops": data_ext_ops,
    "describe_data_contract": describe_data_contract,
    "series_ops": series_ops,
    "list_series_relations": list_series_relations,
    "describe_series_relation": describe_series_relation,
    "post_process_ops": post_process_ops,
    "list_post_process_adapters": list_post_process_adapters,
    "list_post_process_processors": list_post_process_processors,
    "describe_post_process_adapter": describe_post_process_adapter,
    "describe_post_process_processor": describe_post_process_processor,
}


def run_tool(
    catalog: ToolCatalog, name: str, arguments: Dict[str, Any] | None
) -> Dict[str, Any]:
    """执行一张调用单。未知或未实现的工具抛 AgentError。"""
    spec = catalog.get(name)
    if spec is None:
        raise AgentError(f"未知工具：{name}")
    if not spec.implemented:
        raise AgentError(f"工具尚未实现：{spec.name}")
    handler = _HANDLERS.get(spec.name)
    if handler is None:
        from core.modules.agent.core.code.infra.userspace.tools import get_userspace_tool_handler

        handler = get_userspace_tool_handler(
            spec.name,
            builtin_names=catalog.builtin_names(),
        )
    if handler is None:
        raise AgentError(f"工具尚未实现：{spec.name}")
    if arguments is None:
        arguments = {}
    if not isinstance(arguments, dict):
        raise AgentError("工具参数必须是对象")
    return handler(arguments)

"""work 二次分流：lane / kind 推断与工具白名单（见 WORK_LANES.md）。"""

from __future__ import annotations

import re
from typing import FrozenSet, Optional, Tuple

LANE_STRATEGY = "strategy"
LANE_TAG = "tag"
LANE_DATA_OPS = "data_ops"
LANE_DATA_EXT = "data_ext"
LANE_CONFIG = "config_ops"

_FS: FrozenSet[str] = frozenset(
    {
        "list_dir",
        "search_files",
        "read_file",
        "web_search",
        "read_url",
        "search_wiki",
        "lookup_framework_index",
        "lookup_settings_field",
        "lookup_product_version",
        "list_module_docs",
        "search_module_docs",
        "read_module_doc",
        "list_custom_modules",
        "calculator",
        "handoff_work",
        "complete_work_handoff",
    }
)

# ----- strategy -----
_STRAT_READ: FrozenSet[str] = frozenset(
    {
        "read_progress",
        "cancel_job",
        "export_strategy_package",
        "list_strategy_summaries",
        "read_execution_report",
        "read_attribution_report",
        "read_scan_report",
        "read_rolling_report",
        "read_strategy_entity_report",
        "list_strategy_entities",
        "read_sim_series",
        "list_markets",
        "describe_market",
    }
)
_STRAT_AUTHOR = frozenset(
    {
        "create_strategy",
        "write_strategy_files",
        "patch_strategy_settings",
        "validate_strategy",
        "set_strategy_enabled",
        "export_strategy_package",
        "import_strategy_package",
        "delete_strategy_version",
        "prune_strategy_scans",
    }
)
_STRAT_KINDS: dict[str, FrozenSet[str]] = {
    "ideate": frozenset(),
    "author": _STRAT_AUTHOR,
    "run.enumerate": frozenset({"validate_strategy", "start_enumerate"}),
    "run.price_factor": frozenset({"validate_strategy", "start_price_factor"}),
    "run.portfolio": frozenset({"validate_strategy", "start_portfolio"}),
    "run.simulate": frozenset({"validate_strategy", "start_simulate"}),
    "analyze.attribute": frozenset(
        {
            "write_strategy_files",
            "start_attribute_enumerate",
            "start_attribute_price",
            "start_attribute_portfolio",
        }
    ),
    "analyze.rolling": frozenset(
        {
            "write_strategy_rolling",
            "validate_strategy_rolling",
            "start_rolling",
        }
    ),
    "ops.scan": frozenset(
        {
            "validate_strategy",
            "check_scan_readiness",
            "check_data_freshness",
            "start_data_renew",
            "read_renew_progress",
            "list_data_sources",
            "start_scan",
        }
    ),
    "investigate": frozenset(),  # filled below
}
_STRAT_KINDS["investigate"] = frozenset().union(
    *(_STRAT_KINDS[k] for k in _STRAT_KINDS if k != "investigate")
)
# 写作期只读探查（prompt 会让模型用；须在 strategy 闸内）
_STRAT_PROBE = frozenset(
    {
        "list_indicators",
        "list_stock_pool_dimensions",
        "preview_stock_filter",
        "trading_calendar",
        "check_data_freshness",
        "list_data_contract_keys",
        "describe_data_contract",
        "list_tag_summaries",
        "check_scan_readiness",
        "list_markets",
        "describe_market",
    }
)
_STRAT_COMMON = _FS | _STRAT_READ | _STRAT_PROBE
_STRAT_BROAD = frozenset().union(_STRAT_COMMON, *(_STRAT_KINDS.values()))

# ----- tag -----
_TAG_READ = frozenset(
    {"read_progress", "cancel_job", "list_tag_summaries", "read_tag_report"}
)
_TAG_AUTHOR = frozenset(
    {"create_tag", "write_tag_files", "validate_tag", "set_tag_enabled"}
)
_TAG_KINDS: dict[str, FrozenSet[str]] = {
    "ideate": frozenset(),
    "author": _TAG_AUTHOR,
    "run": frozenset({"validate_tag", "start_tag"}),
    "investigate": _TAG_AUTHOR | frozenset({"validate_tag", "start_tag"}),
}
_TAG_PROBE = frozenset(
    {
        "list_indicators",
        "list_data_contract_keys",
        "describe_data_contract",
        "list_stock_pool_dimensions",
        "preview_stock_filter",
        "trading_calendar",
        "check_data_freshness",
    }
)
_TAG_COMMON = _FS | _TAG_READ | _TAG_PROBE
_TAG_BROAD = frozenset().union(_TAG_COMMON, *(_TAG_KINDS.values()))

# ----- data_ops -----
_DOPS_INSPECT = frozenset(
    {
        "list_data_tables",
        "describe_data_table",
        "preview_data_rows",
        "list_data_contract_keys",
        "describe_data_contract",
        "list_data_sources",
        "check_data_freshness",
        "list_indicators",
        "list_stock_pool_dimensions",
        "preview_stock_filter",
        "trading_calendar",
        "duckdb_file_locks",
    }
)
_DOPS_RENEW = frozenset(
    {
        "start_data_renew",
        "read_renew_progress",
        "cancel_job",
        "check_data_freshness",
        "list_data_sources",
    }
)
_DOPS_KINDS: dict[str, FrozenSet[str]] = {
    "renew": _DOPS_RENEW,
    "progress": frozenset({"read_renew_progress", "check_data_freshness"}),
    "inspect": _DOPS_INSPECT,
    "investigate": _DOPS_RENEW | _DOPS_INSPECT,
}
_DOPS_COMMON = _FS | frozenset({"read_progress", "cancel_job"})
_DOPS_BROAD = frozenset().union(_DOPS_COMMON, *(_DOPS_KINDS.values()))

# ----- data_ext -----
_DEXT_TABLE = frozenset(
    {
        "create_table",
        "write_table_files",
        "validate_table",
        "ensure_physical_table",
        "list_data_tables",
        "describe_data_table",
    }
)
_DEXT_DS = frozenset(
    {
        "create_data_source",
        "write_data_source_files",
        "register_data_source",
        "validate_data_source",
        "list_data_sources",
    }
)
_DEXT_DC = frozenset(
    {
        "create_data_contract",
        "write_data_contract_files",
        "register_data_contract_key",
        "validate_data_contract",
        "describe_data_contract",
        "list_data_contract_keys",
    }
)
_DEXT_PPA = frozenset(
    {
        "create_post_process_adapter",
        "write_post_process_adapter_files",
        "validate_post_process_adapter",
        "list_post_process_adapters",
        "describe_post_process_adapter",
    }
)
_DEXT_PPP = frozenset(
    {
        "create_post_process_processor",
        "write_post_process_processor",
        "validate_post_process_processor",
        "list_post_process_processors",
        "describe_post_process_processor",
        "set_post_processor_enabled",
        "set_post_process_run_enabled",
        "get_post_process_run_enabled",
        "run_post_process",
    }
)
_DEXT_SERIES = frozenset(
    {
        "list_series_relations",
        "describe_series_relation",
        "create_series_relation",
        "write_series_relation_settings",
        "validate_series_relation",
        "run_series_relation",
    }
)
_DEXT_KINDS: dict[str, FrozenSet[str]] = {
    "table": _DEXT_TABLE,
    "data_source": _DEXT_DS,
    "data_contract": _DEXT_DC,
    "pp_adapter": _DEXT_PPA,
    "pp_processor": _DEXT_PPP,
    "series_relation": _DEXT_SERIES,
    "investigate": frozenset().union(
        _DEXT_TABLE, _DEXT_DS, _DEXT_DC, _DEXT_PPA, _DEXT_PPP, _DEXT_SERIES
    ),
}
# data_ext 公共：只读探查，避免空 kind 放开全部写工具
_DEXT_COMMON = _FS | frozenset(
    {
        "list_data_tables",
        "describe_data_table",
        "list_data_contract_keys",
        "describe_data_contract",
        "list_data_sources",
        "list_post_process_adapters",
        "list_post_process_processors",
        "list_series_relations",
        "describe_series_relation",
        "get_post_process_run_enabled",
        "preview_disable_module",
        "set_module_enabled",
    }
)
_DEXT_BROAD = frozenset().union(_DEXT_COMMON, *(_DEXT_KINDS.values()))

# ----- config_ops（只读；系统配置写盘未接，mutate=引导）-----
_CFG_INSPECT = _FS | frozenset(
    {"lookup_settings_field", "lookup_product_version", "list_module_docs"}
)
_CFG_KINDS: dict[str, FrozenSet[str]] = {
    "inspect": _CFG_INSPECT,
    "mutate": _CFG_INSPECT,  # 无写工具；同 inspect，引导改配置页
}
_CFG_BROAD = _CFG_INSPECT

_LANE_PACKS = {
    LANE_STRATEGY: (_STRAT_COMMON, _STRAT_KINDS, _STRAT_BROAD),
    LANE_TAG: (_TAG_COMMON, _TAG_KINDS, _TAG_BROAD),
    LANE_DATA_OPS: (_DOPS_COMMON, _DOPS_KINDS, _DOPS_BROAD),
    LANE_DATA_EXT: (_DEXT_COMMON, _DEXT_KINDS, _DEXT_BROAD),
    LANE_CONFIG: (_CFG_INSPECT, _CFG_KINDS, _CFG_BROAD),
}

STRATEGY_KINDS = frozenset(_STRAT_KINDS)

_KIND_RULES_STRATEGY: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (kind, re.compile(pat, re.I))
    for kind, pat in (
        ("investigate", r"报错|校验失败|validate\s*失败|排查|修一下|为什么.*(错|失败)"),
        ("analyze.rolling", r"滚动对照|滚动回测|\brolling\b|滚动窗口"),
        ("analyze.attribute", r"归因|\battribut"),
        ("ops.scan", r"扫描机会|\bscan\b|今日机会|当前.*机会"),
        ("run.simulate", r"\bsimulate\b|三层回测|串联回测|全流程回测"),
        ("run.enumerate", r"机会盘点|\benumerate\b"),
        ("run.price_factor", r"价格回测|price[_\s]?factor|信号.*(有用|有效|没用)"),
        ("run.portfolio", r"资金回测|组合回测|\bportfolio\b|模拟投资"),
        (
            "author",
            r"写策略|改策略|新建策略|创建策略|启用策略|禁用策略|strategy\.py|"
            r"settings\.py|实现.*策略",
        ),
        (
            "ideate",
            r"策略想法|策略思路|设计(一个)?策略|帮我(做|写)个策略|策略点子",
        ),
    )
)

_KIND_RULES_TAG = tuple(
    (kind, re.compile(pat, re.I))
    for kind, pat in (
        ("investigate", r"报错|校验失败|排查"),
        ("run", r"跑标签|打标|start_tag|计算标签"),
        (
            "author",
            r"写标签|改标签|新建标签|创建标签|启用标签|禁用标签|tag\.py",
        ),
        ("ideate", r"标签想法|设计.*标签|帮我(做|写)个标签"),
    )
)

_KIND_RULES_DOPS = tuple(
    (kind, re.compile(pat, re.I))
    for kind, pat in (
        ("investigate", r"renew.*失败|续传.*失败|排查"),
        ("progress", r"续传进度|renew.*进度|读进度"),
        ("renew", r"\brenew\b|续传|更新数据|拉数据|增量更新"),
        ("inspect", r"预览|查表|新鲜度|list_data|有哪些表|数据源列表"),
    )
)

_KIND_RULES_DEXT = tuple(
    (kind, re.compile(pat, re.I))
    for kind, pat in (
        ("investigate", r"报错|校验失败|排查"),
        ("pp_processor", r"后处理编排|post_processor|set_post_process"),
        ("pp_adapter", r"后处理|adapter|PostProcess"),
        ("data_contract", r"数据契约|data_contract|契约"),
        ("data_source", r"数据源|data_source|handler"),
        ("table", r"建表|建一张表|建个表|用户表|create_table|cust_"),
        ("series_relation", r"序列关系|series_relation"),
    )
)

_LANE_TAG_RE = re.compile(r"标签|打标|\btag\b", re.I)
_LANE_DOPS_RE = re.compile(r"\brenew\b|续传|更新数据|拉数据|数据新鲜|预览.*表", re.I)
_LANE_DEXT_RE = re.compile(
    r"建表|建一张表|建个表|数据契约|data_contract|数据源|data_source|adapter|后处理|"
    r"序列关系|series_relation|post_process",
    re.I,
)
_LANE_CFG_RE = re.compile(
    r"data\.json|markets/|database\.json|worker\.json|改配置|系统配置",
    re.I,
)
_LANE_STRAT_RE = re.compile(
    r"策略|回测|扫描|归因|滚动|枚举|price[_\s]?factor|portfolio|"
    r"enumerate|simulate|strategy\.py|strategy/",
    re.I,
)


def infer_work_lane(text: str) -> str:
    raw = str(text or "")
    # 更具体的扩展/配置优先于「策略」泛词
    if _LANE_CFG_RE.search(raw):
        return LANE_CONFIG
    if _LANE_DEXT_RE.search(raw):
        return LANE_DATA_EXT
    if _LANE_DOPS_RE.search(raw):
        return LANE_DATA_OPS
    if _LANE_TAG_RE.search(raw):
        return LANE_TAG
    if _LANE_STRAT_RE.search(raw):
        return LANE_STRATEGY
    return ""


def _infer_kind(text: str, rules: tuple[tuple[str, re.Pattern[str]], ...]) -> str:
    raw = str(text or "")
    for kind, pat in rules:
        if pat.search(raw):
            return kind
    return ""


def infer_strategy_kind(text: str) -> str:
    return _infer_kind(text, _KIND_RULES_STRATEGY)


def resolve_allowlist(lane: str, kind: str) -> FrozenSet[str]:
    pack = _LANE_PACKS.get(str(lane or "").strip())
    if pack is None:
        return frozenset()
    common, kinds, broad = pack
    key = str(kind or "").strip()
    if not key:
        # 未分到具体 kind：只开公共只读，避免 data_ext 等一把梭写盘
        return frozenset(common)
    if key in kinds:
        return frozenset(common | kinds[key])
    return broad


def resolve_strategy_allowlist(kind: str) -> FrozenSet[str]:
    return resolve_allowlist(LANE_STRATEGY, kind)


def parse_task_kind(task_kind: str) -> Tuple[str, str]:
    """``strategy.author`` / ``tag.run`` → (lane, kind)。"""
    raw = str(task_kind or "").strip()
    if "." not in raw:
        if raw in _LANE_PACKS:
            return raw, ""
        return "", ""
    lane, _, rest = raw.partition(".")
    if lane in _LANE_PACKS:
        return lane, rest.strip()
    return "", ""


def parse_strategy_task_kind(task_kind: str) -> Tuple[str, str]:
    lane, kind = parse_task_kind(task_kind)
    if lane == LANE_STRATEGY:
        return lane, kind
    return "", ""


_CONFIRM_UTTERANCE_RE = re.compile(
    r"^(执行|开跑|可以|好的|确认|按这个来|按计划来|就这样|同意)"
    r"([，,。！!\s]*执行)?[。！!？?\s]*$",
    re.I,
)

PENDING_PLAN = "awaiting_plan_confirm"
PENDING_PORTFOLIO = "awaiting_portfolio_confirm"
PENDING_TAG_PLAN = "awaiting_tag_plan_confirm"


def is_plan_confirm_utterance(text: str) -> bool:
    """用户短句确认计划（执行 / 可以 / 按这个来 …）。"""
    return bool(_CONFIRM_UTTERANCE_RE.fullmatch(str(text or "").strip()))


def upgrade_kind_after_confirm(lane: str, kind: str, pending: str) -> str:
    """计划确认通过后放大作业 kind（ideate→author 等）。"""
    pend = str(pending or "").strip()
    lane_key = str(lane or "").strip()
    cur = str(kind or "").strip()
    if pend == PENDING_PORTFOLIO:
        return "run.portfolio" if lane_key == LANE_STRATEGY else cur or "run.portfolio"
    if pend == PENDING_TAG_PLAN:
        if lane_key != LANE_TAG:
            return "author"
        return "author" if cur in ("", "ideate") else cur
    if pend == PENDING_PLAN:
        if lane_key == LANE_STRATEGY:
            return "author" if cur in ("", "ideate") else cur
        if lane_key == LANE_TAG:
            return "author" if cur in ("", "ideate") else cur
    return cur


def resolve_work_tool_gate(
    text: str,
    *,
    continues: bool = False,
    existing_task_kind: str = "",
    pending: str = "",
    handoff_resume: bool = False,
) -> Tuple[str, str, Optional[FrozenSet[str]], bool]:
    """返回 (lane, work_kind, allowlist, force_continues)。

    allowlist 为 None 表示不闸。``force_continues`` 为真时沿用当前 Task（如用户说「执行」）。
    ``handoff_resume``：跨 lane 转交进行中，钉住当前 Task.kind，勿被新话术抢走。
    """
    pend = str(pending or "").strip()
    if pend and is_plan_confirm_utterance(text):
        lane, kind = parse_task_kind(existing_task_kind)
        if lane not in _LANE_PACKS:
            # pending 在但 kind 未带 lane 前缀时，按 pending 猜
            if pend == PENDING_TAG_PLAN:
                lane, kind = LANE_TAG, "ideate"
            elif pend in (PENDING_PLAN, PENDING_PORTFOLIO):
                lane, kind = LANE_STRATEGY, "ideate"
        kind = upgrade_kind_after_confirm(lane, kind, pend)
        return lane, kind, resolve_allowlist(lane, kind), True

    if continues or handoff_resume:
        lane, kind = parse_task_kind(existing_task_kind)
        if lane in _LANE_PACKS:
            # 仍在等确认且非确认短句 → 保持 ideate/只读闸
            if pend and kind == "ideate":
                return lane, kind, resolve_allowlist(lane, kind), True
            return lane, kind, resolve_allowlist(lane, kind), bool(handoff_resume)

    lane = infer_work_lane(text)
    if lane not in _LANE_PACKS:
        return lane, "", None, False

    if lane == LANE_STRATEGY:
        kind = infer_strategy_kind(text)
    elif lane == LANE_TAG:
        kind = _infer_kind(text, _KIND_RULES_TAG)
    elif lane == LANE_DATA_OPS:
        kind = _infer_kind(text, _KIND_RULES_DOPS)
    elif lane == LANE_DATA_EXT:
        kind = _infer_kind(text, _KIND_RULES_DEXT)
    elif lane == LANE_CONFIG:
        kind = "inspect"
    else:
        kind = ""

    return lane, kind, resolve_allowlist(lane, kind), False


def format_task_kind(lane: str, work_kind: str) -> str:
    lane_key = str(lane or "").strip()
    if lane_key not in _LANE_PACKS:
        return "worker"
    wk = str(work_kind or "").strip()
    return f"{lane_key}.{wk}" if wk else lane_key


def ideate_plan_nudge(lane: str) -> str:
    """ideate 轮次强制出计划确认单。"""
    if str(lane or "").strip() == LANE_TAG:
        return (
            "本轮为构思确认（ideate）。请只 reply 输出完整「## 特征标签计划」"
            "（含名称、算什么、股票范围、区间、怎么更新），末尾请用户确认并说「执行」。"
            "确认前不要调用 create_tag / write_tag_files / start_tag。"
        )
    return (
        "本轮为构思确认（ideate）。请只 reply 输出完整「## 测试计划」"
        "（含策略逻辑、名称、**股票样本**、数据、区间、出场规则、本轮做什么；"
        "默认随机约 300 只，勿默认全市场），"
        "末尾请用户确认并说「执行」。确认前不要调用 create/write/start_* 工具。"
    )


__all__ = [
    "LANE_STRATEGY",
    "LANE_TAG",
    "LANE_DATA_OPS",
    "LANE_DATA_EXT",
    "LANE_CONFIG",
    "STRATEGY_KINDS",
    "PENDING_PLAN",
    "PENDING_PORTFOLIO",
    "PENDING_TAG_PLAN",
    "infer_work_lane",
    "infer_strategy_kind",
    "resolve_allowlist",
    "resolve_strategy_allowlist",
    "parse_task_kind",
    "parse_strategy_task_kind",
    "resolve_work_tool_gate",
    "format_task_kind",
    "is_plan_confirm_utterance",
    "upgrade_kind_after_confirm",
    "ideate_plan_nudge",
]

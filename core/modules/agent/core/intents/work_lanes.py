"""work 二次分流：lane / kind 推断与工具白名单。

速查：``docs/backlog/agent_0_6_2/OPEN.md``。
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, FrozenSet, Optional, Tuple

LANE_STRATEGY = "strategy"
LANE_TAG = "tag"
LANE_DATA_OPS = "data_ops"
LANE_DATA_EXT = "data_ext"
LANE_CONFIG = "config_ops"

# 文件/算术/handoff：各 lane 作业步几乎都要
_FS_CORE: FrozenSet[str] = frozenset(
    {
        "list_dir",
        "search_files",
        "read_file",
        "calculator",
        "handoff_work",
        "complete_work_handoff",
    }
)
# 搜网/wiki/说明书：构思与排查才挂，避免 run 每步重贴 schema
_FS_RESEARCH: FrozenSet[str] = frozenset(
    {
        "web_search",
        "read_url",
        "search_knowledge",
        "lookup_settings_field",
        "lookup_product_version",
        "list_custom_modules",
    }
)
# 兼容旧名：全量「通用」= core ∪ research
_FS: FrozenSet[str] = _FS_CORE | _FS_RESEARCH

# ----- strategy -----
_STRAT_READ: FrozenSet[str] = frozenset(
    {
        "read_progress",
        "cancel_job",
        "list_strategy_summaries",
        "read_report",
        "list_strategy_entities",
        "list_markets",
        "describe_market",
    }
)
_STRAT_AUTHOR = frozenset(
    {
        "strategy_ops",
        "export_strategy_package",
        "import_strategy_package",
        "delete_strategy_version",
        "prune_strategy_scans",
    }
)
# 写作/构思期探查（不进 run 公共，省固定税）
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
_STRAT_KINDS: dict[str, FrozenSet[str]] = {
    "ideate": _FS_RESEARCH | _STRAT_PROBE,
    "author": _STRAT_AUTHOR | _STRAT_PROBE,
    "run.enumerate": frozenset({"strategy_ops", "start_strategy_job"}),
    "run.price_factor": frozenset({"strategy_ops", "start_strategy_job"}),
    "run.portfolio": frozenset({"strategy_ops", "start_strategy_job"}),
    "run.simulate": frozenset({"strategy_ops", "start_strategy_job"}),
    "analyze.attribute": frozenset({"strategy_ops", "start_strategy_job"}),
    "analyze.rolling": frozenset({"strategy_ops", "start_strategy_job"}),
    "ops.scan": frozenset(
        {
            "strategy_ops",
            "check_scan_readiness",
            "check_data_freshness",
            "start_data_renew",
            "read_renew_progress",
            "list_data_sources",
            "start_strategy_job",
        }
    )
    | _STRAT_PROBE,
    "investigate": frozenset(),  # filled below
}
_STRAT_KINDS["investigate"] = (
    frozenset().union(*(_STRAT_KINDS[k] for k in _STRAT_KINDS if k != "investigate"))
    | _FS_RESEARCH
    | _STRAT_PROBE
)
# 公共：轻文件 + 报告只读（各 kind 收尾可读）；探查/搜网按 kind 加
_STRAT_COMMON = _FS_CORE | _STRAT_READ
_STRAT_BROAD = frozenset().union(_STRAT_COMMON, *(_STRAT_KINDS.values()))

# ----- tag -----
_TAG_READ = frozenset(
    {
        "read_progress",
        "cancel_job",
        "list_tag_summaries",
        "read_report",
    }
)
_TAG_AUTHOR = frozenset({"tag_ops"})
_TAG_KINDS: dict[str, FrozenSet[str]] = {
    "ideate": frozenset(),
    "author": _TAG_AUTHOR,
    "run": frozenset({"tag_ops"}),
    "investigate": _TAG_AUTHOR,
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
        "data_ext_ops",
        "list_data_tables",
        "describe_data_table",
    }
)
_DEXT_DS = frozenset(
    {
        "data_ext_ops",
        "list_data_sources",
    }
)
_DEXT_DC = frozenset(
    {
        "data_ext_ops",
        "describe_data_contract",
        "list_data_contract_keys",
    }
)
_DEXT_PPA = frozenset(
    {
        "post_process_ops",
        "list_post_process_adapters",
        "describe_post_process_adapter",
    }
)
_DEXT_PPP = frozenset(
    {
        "post_process_ops",
        "list_post_process_processors",
        "describe_post_process_processor",
    }
)
_DEXT_SERIES = frozenset(
    {
        "series_ops",
        "list_series_relations",
        "describe_series_relation",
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
        "post_process_ops",
        "preview_disable_module",
        "set_module_enabled",
    }
)
_DEXT_BROAD = frozenset().union(_DEXT_COMMON, *(_DEXT_KINDS.values()))

# ----- config_ops（只读；系统配置写盘未接，mutate=引导）-----
_CFG_INSPECT = _FS | frozenset(
    {"lookup_settings_field", "lookup_product_version", "read_file", "search_files"}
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
            "investigate",
            r"(请|帮我)?.{0,8}(测试|验证).{0,8}(一下|下)|"
            r"(历史|本机).{0,12}数据.{0,12}(测试|验证|回测)|"
            r"就是这套|按这套准则|开跑看看",
        ),
        (
            "ideate",
            r"策略想法|策略思路|策略点子|"
            r"设计(一个|一条|个)?策略|"
            r"(帮我|请)?.{0,8}(想|设计|构思).{0,12}(一个|一条|个)?.{0,24}策略|"
            r"帮我(做|写)个策略",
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
        ("table", r"建表|建一张表|建个表|用户表|create_table|data_ext_ops|cust_"),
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
    r"策略|回测|扫描|归因|滚动|枚举|准则|price[_\s]?factor|portfolio|"
    r"enumerate|simulate|strategy\.py|strategy/|"
    r"(历史|本机).{0,12}(数据)?.{0,8}(里|上)?.{0,8}(测试|验证)|"
    r"(测试|验证).{0,6}(一下|下)",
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
    r"^("
    r"执行|开跑|开干|开始|可以|好的|确认|同意|没问题|行|中|"
    r"按这个来|按计划来|就这样|测试吧|测吧"
    r")"
    r"([，,。！!\s]*(执行|开始|开跑|开干|测试|测吧|吧))*"
    r"[。！!？?\s]*$",
    re.I,
)
# 无 pending 时的弱开干信号（有限；有 pending 走「默认确认」不靠堆口令）
_CONFIRM_GO_AHEAD_RE = re.compile(
    r"("
    r"确认|执行|开跑|开干|开始|测试|没问题|可以了|按这个|按计划|用现有|测吧|"
    r"请.{0,16}(测试|验证|开跑)|"
    r"(历史|本机).{0,12}(数据)?.{0,8}(里|上)?.{0,8}(测试|验证)|"
    r"(测试|验证).{0,8}(一下|下)|"
    r"就是这套|按这套|按这个准则|"
    r"重新(跑|测|执行)|再(跑|测)(一次|一遍)?|重跑"
    r")",
    re.I,
)
# 真疑问才挡；「看看结果如何」是开干，不是在提问怎么做
_CONFIRM_QUESTION_RE = re.compile(
    r"[吗？?]|(?:^|[^看])怎么|什么意思|哪(个|种)|能不能|可不可以|要不要先|"
    r"(?<!结果)如何(?!)"
)
# 有待确认时：仅这些才继续 ideate / 答疑（默认其余一律开干）
_PENDING_HOLD_RE = re.compile(
    r"("
    r"不要|先别|先不|等等|稍等|再说|先放|取消|先不问|"
    r"不是(这个|这条|这样|前者|后者)|换(一个|条|种|方案)|重新想|再想想|"
    r"什么意思|怎么写|如何写|能不能先|要不要先|先解释|再说明|"
    r"(算法|准则|规则|逻辑|入场|出场).{0,8}(是什么|怎么|如何)|"
    r"(是什么|怎么|如何).{0,8}(算法|准则|规则|逻辑)"
    r")",
    re.I,
)

PENDING_PLAN = "awaiting_plan_confirm"
PENDING_PORTFOLIO = "awaiting_portfolio_confirm"
PENDING_TAG_PLAN = "awaiting_tag_plan_confirm"


def is_plan_confirm_utterance(text: str, *, loose: bool = False) -> bool:
    """用户确认计划 / 明确要求开测（无 Task 态时的弱信号）。

    默认只认短句（执行 / 可以 / 确认，开始…）。
    ``loose=True``：也认「请测试」等；**有 pending 时请用 ``is_go_now``**。
    """
    raw = str(text or "").strip()
    if not raw:
        return False
    if _CONFIRM_UTTERANCE_RE.fullmatch(raw):
        return True
    if not loose:
        return False
    if len(raw) > 120:
        return False
    if _CONFIRM_QUESTION_RE.search(raw) and not _CONFIRM_GO_AHEAD_RE.search(raw):
        return False
    if _CONFIRM_GO_AHEAD_RE.search(raw):
        if re.search(r"(怎么写|如何写|什么意思|能不能先|要不要先)", raw):
            return False
        return True
    return False


def is_pending_hold_utterance(text: str) -> bool:
    """待确认时用户明确要停/换题/追问方案 → 不升级。"""
    raw = str(text or "").strip()
    if not raw:
        return True
    if _PENDING_HOLD_RE.search(raw):
        return True
    # 票名纠错 / 改口：不是确认开干
    try:
        from core.modules.agent.core.nav.patterns import is_name_correction

        if is_name_correction(raw):
            return True
    except Exception:
        pass
    # 纯疑问且无短确认口令 → 先答疑，不开跑
    if _CONFIRM_QUESTION_RE.search(raw) and not _CONFIRM_UTTERANCE_RE.fullmatch(raw):
        return True
    return False


def is_go_now(
    text: str,
    *,
    pending: str = "",
    loose: bool = True,
    pending_intent: str = "",
) -> bool:
    """是否开干。

    - 有 ``pending_intent``（LLM/正则 pending 分流）：仅 ``confirm`` 开干
    - 有 ``pending`` 无 intent：弱兜底——默认 True，仅 hold 口令除外
    - 无 ``pending``：退回短句 + 弱开干正则
    """
    intent = str(pending_intent or "").strip().lower()
    if intent:
        return intent == "confirm"
    if str(pending or "").strip():
        if is_pending_hold_utterance(text):
            return False
        raw = str(text or "").strip()
        return bool(raw) and len(raw) <= 200
    return is_plan_confirm_utterance(text, loose=loose)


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
            # 用户说开始/测试：要能写文件并开跑，不能停在只写不跑的 author
            if cur in ("", "ideate", "author"):
                return "investigate"
            return cur
        if lane_key == LANE_TAG:
            return "run" if cur in ("", "ideate", "author") else cur
    return cur


def resolve_work_tool_gate(
    text: str,
    *,
    continues: bool = False,
    existing_task_kind: str = "",
    pending: str = "",
    handoff_resume: bool = False,
    pending_intent: str = "",
) -> Tuple[str, str, Optional[FrozenSet[str]], bool]:
    """返回 (lane, work_kind, allowlist, force_continues)。

    allowlist 为 None 表示不闸。``force_continues`` 为真时沿用当前 Task（如用户说「执行」）。
    ``handoff_resume``：跨 lane 转交进行中，钉住当前 Task.kind，勿被新话术抢走。
    ``pending_intent``：pending 子分流结果（confirm/clarify/revise/abort）；有则优先生效。
    """
    pend = str(pending or "").strip()
    intent = str(pending_intent or "").strip().lower()
    # 有待确认 → 开干看 pending_intent / 弱兜底（口令正则只作无模型时）
    go_now = is_go_now(
        text, pending=pend, loose=True, pending_intent=intent
    )
    if go_now:
        lane, kind = parse_task_kind(existing_task_kind)
        if lane not in _LANE_PACKS:
            if pend == PENDING_TAG_PLAN:
                lane, kind = LANE_TAG, "ideate"
            else:
                lane, kind = LANE_STRATEGY, "ideate"
        if pend:
            kind = upgrade_kind_after_confirm(lane, kind, pend)
        elif lane == LANE_STRATEGY and kind in ("", "ideate", "author"):
            kind = "investigate"
        elif lane == LANE_TAG and kind in ("", "ideate", "author"):
            kind = "run"
        elif lane == LANE_STRATEGY and not kind:
            kind = "investigate"
        return lane, kind, resolve_allowlist(lane, kind), True

    # pending clarify/revise/abort：保持 ideate 只读，勿升闸
    hold_pending = pend and intent in {"clarify", "revise", "abort"}
    if hold_pending or (
        pend and not intent and is_pending_hold_utterance(text)
    ):
        lane, kind = parse_task_kind(existing_task_kind)
        if lane not in _LANE_PACKS:
            if pend == PENDING_TAG_PLAN:
                lane, kind = LANE_TAG, "ideate"
            else:
                lane, kind = LANE_STRATEGY, "ideate"
        if kind != "ideate":
            kind = "ideate"
        return lane, kind, resolve_allowlist(lane, kind), True

    if continues or handoff_resume:
        lane, kind = parse_task_kind(existing_task_kind)
        if lane in _LANE_PACKS:
            # 待确认且用户明确 hold → 保持 ideate 只读；其余开干已在上方处理
            if pend and kind == "ideate":
                return lane, kind, resolve_allowlist(lane, kind), True
            return lane, kind, resolve_allowlist(lane, kind), bool(handoff_resume)

    lane = infer_work_lane(text)
    if lane not in _LANE_PACKS:
        # 本句推不出 lane：硬恢复进行中的 Task（控制面用 Task，不靠投影碰运气）
        prev_lane, prev_kind = parse_task_kind(existing_task_kind)
        if prev_lane in _LANE_PACKS:
            if pend and prev_kind == "ideate" and (
                (intent and intent != "confirm")
                or (not intent and is_pending_hold_utterance(text))
            ):
                return (
                    prev_lane,
                    prev_kind,
                    resolve_allowlist(prev_lane, prev_kind),
                    True,
                )
            if prev_lane == LANE_STRATEGY and prev_kind in ("", "ideate", "author"):
                prev_kind = "investigate"
            elif prev_lane == LANE_TAG and prev_kind in ("", "ideate", "author"):
                prev_kind = "run"
            return (
                prev_lane,
                prev_kind,
                resolve_allowlist(prev_lane, prev_kind),
                True,
            )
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


def ideate_plan_nudge(
    lane: str, *, plan: Optional[Dict[str, Any]] = None
) -> str:
    """ideate 轮次：结构化 plan 对象 + 短确认卡，突出「回复执行」。

    产品定案（笼统提问）：**直接给出具体算法**等确认，禁止空追问、禁止复读用户原话。
    ``plan``：当前 task.plan（revise 时带上，模型在其上改并输出完整新对象）。
    """
    current = ""
    if isinstance(plan, dict) and plan:
        try:
            current = (
                "当前计划对象（在其上改，输出完整新对象）："
                + json.dumps(plan, ensure_ascii=False)
                + "\n"
            )
        except (TypeError, ValueError):
            current = ""
    if str(lane or "").strip() == LANE_TAG:
        return (
            "本轮为构思确认（ideate）。只输出一个 JSON："
            '{"action":"propose_plan","plan":{"kind":"tag","one_liner":"<具体可算目标>",'
            '"defaults":["…"]},"reply":"<同一张短「## 特征标签计划」卡全文>"}。'
            "一句话目标须具体可算，禁止复读用户问句；"
            "reply 卡 ≤10 行：一句话目标 + 最多 4 条默认（范围/区间/更新/本轮）"
            "+ 加粗「请回复执行」+ [下一步]。不要长背景、不要反问用户。"
            + current
            + "确认前不要 tag_ops。"
        )
    return (
        "本轮为构思确认（ideate）。用户话可以很笼统——你必须**直接 invent 一条可检验准则**，"
        "只输出一个 JSON："
        '{"action":"propose_plan","plan":{"kind":"test","one_liner":"<主题池+入场信号>",'
        '"pool":"…","entry":"…","exits":"…","key":"…","defaults":["…"]},'
        '"reply":"<同一张短「## 测试计划」卡全文>"}，**不要追问、不要让用户先补充**。'
        "「一句话」= 主题池 + 入场信号（可带一句出场），例如"
        "「科技股中收盘价站上 20 日均线且当日成交额高于近 20 日均额，按默认止盈止损验证」。"
        "禁止复读用户原句，禁止「按你的要求定默认配置」「帮我想一个…」空话。"
        "默认列表须含一行「策略 key：`…`」（用系统提示/用户附注里的 key，没有就 invent 一个 draft_时间戳）；"
        "再跟样本约 300、日线全区间、出场止损 10%/止盈 10%·20%/最长 30 日、"
        "本轮机会盘点+价格回测 + 加粗「请回复执行」+ [下一步]。"
        "reply 卡全文尽量不超过 12 行；plan 与 reply 内容保持一致。"
        "禁止 A/B 论文。缺数据就写「本轮先测××」仍给出执行口。"
        + current
        + "确认前不要 create/write/start_*。"
    )


def ideate_clarify_nudge(lane: str, *, digest: str = "") -> str:
    """待确认下用户追问算法/准则：说明已有计划，禁止再出一张空确认卡。"""
    tip = str(digest or "").strip()
    tip_line = f"当前计划一句话是：「{tip}」。" if tip else "请根据上文「## 测试计划」说明。"
    _ = lane
    return (
        "用户在问**当前待确认计划**的算法/准则，不是要你新开一张计划。"
        f"{tip_line}"
        "用 3～6 句自然语言讲清：选什么池、何时入场、默认出场；"
        "可以承认这是你代为拟定的默认算法，用户可改。"
        "不要再输出「## 测试计划」整卡；末尾一句提醒：没问题请回复「执行」。"
        "确认前不要 create/write/start_*。"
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
    "is_go_now",
    "is_pending_hold_utterance",
    "is_plan_confirm_utterance",
    "upgrade_kind_after_confirm",
    "ideate_plan_nudge",
    "ideate_clarify_nudge",
]

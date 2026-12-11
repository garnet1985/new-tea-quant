"""work 一级 / 二级分支。

产品路径用模型判定入口；正则仅作无 provider / 失败时的弱兜底。
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, Literal, Optional, Tuple

WorkBranch = Literal[
    "scan",
    "strategy",
    "tag",
    "data",
    "analyze",
    "postprocess",
    "general",
]

logger = logging.getLogger(__name__)

_ENTRY_IDS = frozenset(
    {
        "work/scan",
        "work/strategy_author",
        "work/strategy_improve",
        "work/tag_create",
        "work/tag_update",
        "work/data_renew",
        "work/data_lookup",
        "work/data_contract",
        "work/analyze",
        "work/post_adapter",
        "work/post_orchestrate",
        "work/general",
    }
)

StrategySub = Literal["author", "improve"]
TagSub = Literal["create", "update"]
DataSub = Literal["renew", "lookup", "contract"]
PostSub = Literal["adapter", "orchestrate"]

BRANCH_SCAN = "scan"
BRANCH_STRATEGY = "strategy"
BRANCH_TAG = "tag"
BRANCH_DATA = "data"
BRANCH_ANALYZE = "analyze"
BRANCH_POST = "postprocess"
BRANCH_GENERAL = "general"

# ----- 一级 -----
_SCAN_RE = re.compile(
    r"(扫描|扫一下|扫一扫|扫下|今日机会|当前.{0,6}机会|有没有机会|\bscan\b)",
    re.I,
)
_TAG_RE = re.compile(
    r"(标签|打标|\btag\b)",
    re.I,
)
_POST_RE = re.compile(
    r"(后处理|post[_\s-]?process|adapter|适配器)",
    re.I,
)
_ANALYZE_RE = re.compile(
    r"(数据关联|序列关系|series[_\s-]?relation|关联(数据|序列))",
    re.I,
)
_DATA_RE = re.compile(
    r"("
    r"更新(一下|下)?数据|刷新(一下|下)?数据|数据(更新|续期|renew)|"
    r"数据契约|data[_\s-]?contract|"
    r"(查|看|有没有).{0,8}(本地|本机)?数据|"
    r"(本地|本机).{0,8}(有没有|有无|是否有)|"
    r"数据源|data[_\s-]?source|沪深日线"
    r")",
    re.I,
)
_GENERAL_RE = re.compile(
    r"("
    r"(启用|停用|打开|关闭).{0,12}(策略|标签|模块)|"
    r"导出|导入|export|import|"
    r"校验策略|策略校验|校验标签|标签校验"
    r")",
    re.I,
)
_STRATEGY_IMPROVE_RE = re.compile(
    r"(改进|优化|归因|滚动|对照|对比).{0,16}(策略|回测|参数)?|"
    r"(策略|回测).{0,12}(改进|优化|归因|滚动)",
    re.I,
)
_STRATEGY_AUTHOR_RE = re.compile(
    r"("
    r"(写|建|创建|新建|制定).{0,12}策略|"
    r"改(一下|下)?.{0,8}(止损|止盈|参数|settings)|"
    r"(回测|重跑|校验).{0,8}(策略)?"
    r")",
    re.I,
)

# ----- 二级 -----
_TAG_UPDATE_RE = re.compile(
    r"(更新|改|修|刷新).{0,8}标签|标签.{0,8}(更新|改|刷新|定义)",
    re.I,
)
_DATA_CONTRACT_RE = re.compile(r"契约|data[_\s-]?contract|存储(路径|位置)", re.I)
_DATA_LOOKUP_RE = re.compile(
    r"(查|看|有没有|是否有|列(一下)?).{0,12}(数据|表|源|日线)|"
    r"(本地|本机).{0,8}(有|有没有|有无|数据)",
    re.I,
)
_POST_ADAPTER_RE = re.compile(r"adapter|适配器", re.I)


def classify_strategy_sub(text: str) -> StrategySub:
    raw = str(text or "").strip()
    if _STRATEGY_IMPROVE_RE.search(raw):
        return "improve"
    return "author"


def classify_tag_sub(text: str) -> TagSub:
    raw = str(text or "").strip()
    if _TAG_UPDATE_RE.search(raw):
        return "update"
    return "create"


def classify_data_sub(text: str) -> DataSub:
    raw = str(text or "").strip()
    if _DATA_CONTRACT_RE.search(raw):
        return "contract"
    if _DATA_LOOKUP_RE.search(raw) and not re.search(r"更新|刷新|续期|renew", raw, re.I):
        return "lookup"
    return "renew"


def classify_post_sub(text: str) -> PostSub:
    raw = str(text or "").strip()
    if _POST_ADAPTER_RE.search(raw):
        return "adapter"
    return "orchestrate"


def classify_branch(text: str) -> WorkBranch:
    """一级动机；同句多信号时按专一程度优先。"""
    raw = str(text or "").strip()
    if not raw:
        return BRANCH_STRATEGY
    if _SCAN_RE.search(raw):
        return BRANCH_SCAN
    if _TAG_RE.search(raw):
        return BRANCH_TAG
    if _POST_RE.search(raw):
        return BRANCH_POST
    if _ANALYZE_RE.search(raw):
        return BRANCH_ANALYZE
    if _GENERAL_RE.search(raw):
        return BRANCH_GENERAL
    if _DATA_RE.search(raw):
        return BRANCH_DATA
    if _STRATEGY_IMPROVE_RE.search(raw) or _STRATEGY_AUTHOR_RE.search(raw):
        return BRANCH_STRATEGY
    # 默认策略（「回测一下」等 FORCE_WORK 已进 work）
    return BRANCH_STRATEGY


def resolve_entry_regex(text: str) -> Tuple[WorkBranch, str, str]:
    """返回 (一级, 二级或 '', 入口 chain id)。正则弱兜底。"""
    branch = classify_branch(text)
    if branch == BRANCH_SCAN:
        return branch, "", "work/scan"
    if branch == BRANCH_STRATEGY:
        sub = classify_strategy_sub(text)
        return branch, sub, f"work/strategy_{sub}"
    if branch == BRANCH_TAG:
        sub = classify_tag_sub(text)
        return branch, sub, f"work/tag_{sub}"
    if branch == BRANCH_DATA:
        sub = classify_data_sub(text)
        return branch, sub, f"work/data_{sub}"
    if branch == BRANCH_ANALYZE:
        return branch, "", "work/analyze"
    if branch == BRANCH_POST:
        sub = classify_post_sub(text)
        return branch, sub, f"work/post_{sub}"
    return branch, "", "work/general"


def resolve_entry(
    text: str,
    *,
    provider_id: str = "",
    billing: Optional[Dict[str, Any]] = None,
    session_id: str = "",
) -> Tuple[WorkBranch, str, str]:
    """有 provider → 模型选入口；否则 / 失败 → 正则弱兜底。"""
    pid = str(provider_id or "").strip()
    if pid:
        decided = _resolve_entry_llm(
            text,
            provider_id=pid,
            billing=billing,
            session_id=session_id,
        )
        if decided is not None:
            return _unpack_entry(decided)
    return resolve_entry_regex(text)


def _unpack_entry(entry_id: str) -> Tuple[WorkBranch, str, str]:
    eid = str(entry_id or "").strip()
    if eid == "work/scan":
        return BRANCH_SCAN, "", eid
    if eid == "work/strategy_author":
        return BRANCH_STRATEGY, "author", eid
    if eid == "work/strategy_improve":
        return BRANCH_STRATEGY, "improve", eid
    if eid == "work/tag_create":
        return BRANCH_TAG, "create", eid
    if eid == "work/tag_update":
        return BRANCH_TAG, "update", eid
    if eid == "work/data_renew":
        return BRANCH_DATA, "renew", eid
    if eid == "work/data_lookup":
        return BRANCH_DATA, "lookup", eid
    if eid == "work/data_contract":
        return BRANCH_DATA, "contract", eid
    if eid == "work/analyze":
        return BRANCH_ANALYZE, "", eid
    if eid == "work/post_adapter":
        return BRANCH_POST, "adapter", eid
    if eid == "work/post_orchestrate":
        return BRANCH_POST, "orchestrate", eid
    return BRANCH_GENERAL, "", "work/general"


def _resolve_entry_llm(
    text: str,
    *,
    provider_id: str,
    billing: Optional[Dict[str, Any]],
    session_id: str = "",
) -> Optional[str]:
    from core.modules.agent.contracts import AgentError
    from core.modules.agent.core.infra.llm.complete import (
        accumulate_billing,
        complete_result,
        note_ask,
    )
    from core.modules.agent.core.infra.llm.decision import json_object
    from core.modules.agent.core.infra.llm.prompt_loader import load_prompt
    from core.modules.agent.core.infra.llm.turn_context import get_turn_id
    from core.modules.agent.core.policy.conf import (
        CLASSIFIER_MAX_TOKENS_LIGHT,
        CLASSIFIER_TEMPERATURE,
        PRODUCT_PROVIDER_ID,
    )

    raw = str(text or "").strip()
    if not raw:
        return None
    try:
        extra = None
        if provider_id == PRODUCT_PROVIDER_ID:
            ntq: Dict[str, Any] = {"phase": "navigate", "intent": None}
            turn_id = ""
            if isinstance(billing, dict):
                turn_id = str(billing.get("turn_id") or "").strip()
            if not turn_id:
                turn_id = get_turn_id()
            if turn_id:
                ntq["turn_id"] = turn_id
            extra = {"ntq": ntq}
        from core.modules.agent.core.nav.router import nav_user_with_memory

        user_body = nav_user_with_memory(raw, session_id)
        messages = [
            {
                "role": "system",
                "content": load_prompt("nav/prompts/work_branch.md").rstrip(),
            },
            {"role": "user", "content": user_body},
        ]
        result = complete_result(
            messages,
            provider_id=provider_id,
            max_tokens=CLASSIFIER_MAX_TOKENS_LIGHT,
            temperature=CLASSIFIER_TEMPERATURE,
            extra_body=extra,
        )
        accumulate_billing(
            billing, result.ntq if isinstance(result.ntq, dict) else None
        )
        note_ask(
            billing,
            phase="navigate",
            intent="work_branch",
            messages=messages,
            reply=result.reply,
            usage=result.usage if isinstance(result.usage, dict) else None,
            ntq=result.ntq if isinstance(result.ntq, dict) else None,
            model=str(result.model or ""),
            provider_id=str(result.provider_id or provider_id or ""),
        )
        payload = json_object(result.reply)
        if not isinstance(payload, dict):
            try:
                payload = json.loads(str(result.reply or "").strip())
            except (TypeError, ValueError, json.JSONDecodeError):
                payload = None
        if not isinstance(payload, dict):
            return None
        entry = str(payload.get("entry") or "").strip()
        if entry in _ENTRY_IDS:
            return entry
    except (AgentError, OSError, TimeoutError, ValueError) as exc:
        logger.warning("work branch classifier failed: %s", exc)
    except Exception as exc:
        logger.warning("work branch classifier unexpected: %s", exc)
    return None

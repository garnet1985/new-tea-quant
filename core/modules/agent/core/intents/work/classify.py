"""work 一级 / 二级分支（rule 骨架；语意总门仍由 root classifier）。"""

from __future__ import annotations

import re
from typing import Literal, Tuple

WorkBranch = Literal[
    "scan",
    "strategy",
    "tag",
    "data",
    "analyze",
    "postprocess",
    "general",
]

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


def resolve_entry(text: str) -> Tuple[WorkBranch, str, str]:
    """返回 (一级, 二级或 '', 入口 chain id)。"""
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

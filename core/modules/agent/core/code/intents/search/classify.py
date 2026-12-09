"""search 二级：in_app | out_of_app。"""

from __future__ import annotations

import re
from typing import Literal

from core.modules.agent.core.code.nav import patterns as P

SearchBranch = Literal["in_app", "out_of_app"]

BRANCH_IN = "in_app"
BRANCH_OUT = "out_of_app"

# 本机可核对：版本、有没有某数据/策略、目录里有什么
_IN_APP_RE = re.compile(
    r"("
    r"(本机|本地|有没有|是否有|装了|安装了).{0,16}(数据|策略|版本|模块|表|wiki)|"
    r"(NTQ|新茶).{0,12}(版本|有没有)|"
    r"list_strategy|数据源|data_contract|userspace|"
    r"哪个策略|策略列表|有哪些(策略|表)"
    r")",
    re.IGNORECASE,
)


def is_in_app_search(text: str) -> bool:
    raw = str(text or "").strip()
    return bool(raw and _IN_APP_RE.search(raw))


def is_out_of_app_search(text: str) -> bool:
    """外网/行情事实：直接 web，不先本地空转。"""
    raw = str(text or "").strip()
    if not raw:
        return False
    if is_in_app_search(raw):
        return False
    if P.is_spot_quote_question(raw) or P.is_web_knowledge_question(raw):
        return True
    return False


def classify_branch(text: str) -> SearchBranch:
    if is_out_of_app_search(text):
        return BRANCH_OUT
    return BRANCH_IN

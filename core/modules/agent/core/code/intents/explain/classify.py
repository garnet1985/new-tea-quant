"""explain 二级：external | concept | report | code。

概念与原理合并为 concept。external / 本地不够时借 search 兜底。
"""

from __future__ import annotations

import re
from typing import Literal

from core.modules.agent.core.code.executor.explain.patterns import (
    is_architecture_question,
)
from core.modules.agent.core.code.nav import patterns as P

ExplainBranch = Literal["external", "concept", "report", "code"]

BRANCH_EXTERNAL = "external"
BRANCH_CONCEPT = "concept"
BRANCH_REPORT = "report"
BRANCH_CODE = "code"

# 本机产物：报告 / 回测 / 扫描结果 / 中间层数据
_REPORT_RE = re.compile(
    r"("
    r"回测报告|扫描报告|归因报告|执行报告|"
    r"读(一下|读)?(这份|这个)?报告|"
    r"(这份|这个|上次|刚才).{0,8}(报告|回测|扫描|归因)|"
    r"报告里|"
    r"中间(数据|结果|层)|"
    r"枚举结果|机会数|资金曲线|回撤|"
    r"read_execution_report|execution_report"
    r")",
    re.IGNORECASE,
)

# 代码 / 调用链 / API 实现（core 只读；userspace 可读可改但不在 explain 写）
_CODE_RE = re.compile(
    r"("
    r"调用链|call\s*chain|追踪.{0,6}(调用|代码)|"
    r"(这段|这个|那个).{0,12}(代码|函数|实现|源码)|"
    r"(读|看|讲).{0,8}(一下)?.{0,8}(源码|代码|实现)|"
    r"(怎么|如何).{0,8}(实现|调用)|"
    r"API\s*(文档|怎么用|签名)|"
    r"\b[a-z_][a-z0-9_]{2,}\s*\(|"  # 函数名(
    r"\.py\b|源码里|代码里"
    r")",
    re.IGNORECASE,
)


def is_report_question(text: str) -> bool:
    raw = str(text or "").strip()
    return bool(raw and _REPORT_RE.search(raw))


def is_code_question(text: str) -> bool:
    raw = str(text or "").strip()
    return bool(raw and _CODE_RE.search(raw))


def is_external_question(text: str) -> bool:
    """app 外事实：新闻/宏观/现价等——借 search 兜底。"""
    raw = str(text or "").strip()
    if not raw:
        return False
    if is_report_question(raw) or is_code_question(raw):
        return False
    if is_architecture_question(raw) or P.is_manual_question(raw):
        return False
    if P.is_spot_quote_question(raw) or P.is_web_knowledge_question(raw):
        return True
    return False


def classify_branch(text: str) -> ExplainBranch:
    raw = str(text or "").strip()
    if is_report_question(raw):
        return BRANCH_REPORT
    if is_code_question(raw):
        return BRANCH_CODE
    if is_external_question(raw):
        return BRANCH_EXTERNAL
    return BRANCH_CONCEPT

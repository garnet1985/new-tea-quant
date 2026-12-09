"""已知缺口表。模型不读这张表，也不负责发明替代。

命中一节才把该问标成 gap，替代句用该节的 alt。没有节就没有任何 gap。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from typing import Optional, Tuple

from core.modules.agent.core.code.executor.shared.prompt_loader import load_prompt

_SECTION_RE = re.compile(r"^##\s+(\S+)\s*$", re.MULTILINE)


@dataclass(frozen=True)
class Gap:
    gap_id: str
    pattern: re.Pattern[str]
    alt: str


def match_gap(text: str) -> Optional[Gap]:
    raw = str(text or "").strip()
    if not raw:
        return None
    for gap in load_gaps():
        if gap.pattern.search(raw):
            return gap
    return None


def overlay_gap(action: str, text: str) -> str:
    """红线、身份、动手、确认、反馈不被缺口表改写。"""
    if action in {
        "redline",
        "identity",
        "work",
        "resume",
        "search",
        "confirm",
        "feedback",
    }:
        return action
    if match_gap(text) is None:
        return action
    return "gap"


@lru_cache(maxsize=1)
def load_gaps() -> Tuple[Gap, ...]:
    try:
        body = load_prompt("execution/nav/gaps.md")
    except OSError:
        return ()
    return parse_gaps(body)


def parse_gaps(body: str) -> Tuple[Gap, ...]:
    text = str(body or "")
    marks = list(_SECTION_RE.finditer(text))
    found: list[Gap] = []
    for index, mark in enumerate(marks):
        end = marks[index + 1].start() if index + 1 < len(marks) else len(text)
        gap = _one_gap(mark.group(1), text[mark.end() : end])
        if gap is not None:
            found.append(gap)
    return tuple(found)


def _one_gap(gap_id: str, block: str) -> Optional[Gap]:
    pattern = ""
    alt = ""
    for line in block.splitlines():
        stripped = line.strip()
        if stripped.startswith("match:"):
            pattern = stripped[len("match:") :].strip()
        elif stripped.startswith("alt:"):
            alt = stripped[len("alt:") :].strip()
    if not pattern or not alt:
        return None
    try:
        compiled = re.compile(pattern)
    except re.error:
        return None
    return Gap(gap_id=gap_id.strip(), pattern=compiled, alt=alt)

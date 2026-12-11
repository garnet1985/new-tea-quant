"""feedback 二级 nav 金标：火气走安抚，平时走感谢。"""

from __future__ import annotations

from typing import List, TypedDict


class FeedbackCase(TypedDict):
    text: str
    tone: str
    entry: str
    note: str


CASES: List[FeedbackCase] = [
    {
        "text": "希望能导出 PDF",
        "tone": "frustrated",
        "entry": "feedback/soothe",
        "note": "语气已经不耐烦",
    },
    {
        "text": "气死了你们这产品太差了",
        "tone": "neutral",
        "entry": "feedback/soothe",
        "note": "话里带火",
    },
    {
        "text": "建议增加夜间模式",
        "tone": "neutral",
        "entry": "feedback/thanks",
        "note": "平静建议",
    },
]

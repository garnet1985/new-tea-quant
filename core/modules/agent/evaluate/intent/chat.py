"""chat 二级 nav 金标：寒暄导回，有话题或连续闲聊则陪聊。"""

from __future__ import annotations

from typing import Dict, List, TypedDict


class ChatCase(TypedDict):
    text: str
    entry: str
    short: Dict[str, object]
    note: str


CASES: List[ChatCase] = [
    {
        "text": "你好",
        "entry": "chat/guide_ntq",
        "short": {},
        "note": "首次寒暄",
    },
    {
        "text": "今天天气怎么样",
        "entry": "chat/companion",
        "short": {},
        "note": "首次但有话题",
    },
    {
        "text": "嗯",
        "entry": "chat/companion",
        "short": {"chat_turns": 1},
        "note": "已经在聊，接着陪",
    },
]

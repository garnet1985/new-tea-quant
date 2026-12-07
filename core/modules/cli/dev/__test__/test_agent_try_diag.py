"""agent_try 诊断：工具 → 找答案路径（路径诊断）。"""

from __future__ import annotations

from io import StringIO
from contextlib import redirect_stdout

from core.modules.cli.dev.handlers import DevHandlers


def test_paths_from_tools_maps_explain_routes() -> None:
    paths = DevHandlers._paths_from_tools(
        ["web_search✓", "search_wiki✗", "get_spot_quote✓", "read_file", "lookup_framework_index"]
    )
    assert paths == [
        "wiki（本地文档）",
        "核心内置文档",
        "用户代码",
        "互联网",
        "报价",
    ]


def test_exec_diag_emphasizes_answer_paths() -> None:
    buf = StringIO()
    with redirect_stdout(buf):
        DevHandlers._print_agent_try_exec(
            {
                "_acts": [
                    {
                        "action": "explain",
                        "lane": "explain.find",
                        "tools": [],
                        "handoff": False,
                    }
                ],
                "ask_count": 2,
                "ask_log": [
                    {"phase": "navigate", "intent": ""},
                    {"phase": "act", "intent": "explain"},
                ],
                "catfood_spent": 0.0,
            },
            handoff=False,
        )
    text = buf.getvalue()
    assert "guider" not in text  # renamed away
    assert "paths: (模型直答" in text
    assert "lane: explain.find" in text
    assert "tools: (none)" in text

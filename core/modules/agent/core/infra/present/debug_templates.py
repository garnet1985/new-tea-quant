"""Debug 口令：整句等于某个显示模版文件名才跳过模型。

口令是 ``display_templates/`` 里的文件名（不含扩展名），一律以「测试」开头。
一种模版一个文件、一句口令。未开 debug 时不生效。这是封闭口令，不是意图分类。
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

_DIR = Path(__file__).resolve().parent / "display_templates"


def load_display_template(name: str) -> str:
    """按文件名读取显示模版。对不上则空字符串。"""
    raw = str(name or "").strip()
    if not raw.startswith("测试") or any(ch in raw for ch in "/\\"):
        return ""
    path = (_DIR / f"{raw}.md").resolve()
    if path.parent != _DIR.resolve() or not path.is_file():
        return ""
    return path.read_text(encoding="utf-8").strip()


def debug_template_reply(text: str) -> Optional[str]:
    """整句命中则返回该模版正文；未开 debug 或对不上文件则 ``None``。"""
    if not _debug_on():
        return None
    body = load_display_template(str(text or "").strip())
    return body or None


def _debug_on() -> bool:
    from core.infra.project_context import ProjectContext

    if ProjectContext.is_debug():
        return True
    try:
        from core.modules.agent.core.infra.lab.chain_log import debug_enabled

        return bool(debug_enabled())
    except Exception:
        return False

"""从 ``agent/core/`` 加载文案（md/txt；跟功能包走，不在 py 里堆大段中文）。"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Dict, Mapping, Optional, Sequence, Tuple

# shared → executor → core/
_CORE_ROOT = Path(__file__).resolve().parents[2]
_SECTION_RE = re.compile(r"^##\s+(\S+)\s*$", re.MULTILINE)
_VAR_RE = re.compile(r"\{\{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*\}\}")

# intents/<intent>/prompts/replies.md；nav 固定文案；brand 兜底
_REPLY_FILES: Tuple[str, ...] = (
    "intents/identity/prompts/replies.md",
    "intents/redline/prompts/replies.md",
    "intents/advice/prompts/replies.md",
    "intents/unknown/prompts/replies.md",
    "nav/prompts/replies.md",
    "intents/explain/prompts/replies.md",
    "brand/whoiam.md",
    "brand/responsibility.md",
)

_NUDGE_FILES = {
    "explain": "intents/explain/prompts/nudges.md",
    "worker": "intents/work/prompts/nudges.md",
}


def content_root() -> Path:
    """Agent core 根（prompts / brand / templates 均相对此路径）。"""
    return _CORE_ROOT


def load_prompt(rel_path: str, *, variables: Optional[Mapping[str, str]] = None) -> str:
    """Load ``core/<rel_path>`` and substitute ``{{name}}`` placeholders."""
    text = _read_file(rel_path)
    if not variables:
        return text
    return _substitute(text, variables)


def load_section(rel_path: str, key: str) -> str:
    """Load a ``## key`` section from a multi-section markdown file."""
    sections = _sections(rel_path)
    needle = str(key or "").strip()
    body = sections.get(needle)
    if body is None:
        raise KeyError(f"prompt section not found: {rel_path}##{needle}")
    return body


def load_reply(key: str, *, variables: Optional[Mapping[str, str]] = None) -> str:
    text = _reply_from_active_policy(key)
    if text is None:
        text = _load_section_from(_REPLY_FILES, key)
    if not variables:
        return text
    return _substitute(text, variables)


def _reply_from_active_policy(key: str) -> Optional[str]:
    """产品态：优先远端 policy.sections.replies。"""
    try:
        from core.modules.agent.core.policy_bind import active_policy_sections
    except ImportError:
        return None
    sections = active_policy_sections()
    if not sections:
        return None
    replies = sections.get("replies")
    if not isinstance(replies, dict):
        return None
    body = replies.get(str(key or "").strip())
    if body is None:
        return None
    text = str(body).strip()
    return (text + "\n") if text else None


def load_nudge(role: str, key: str, *, variables: Optional[Mapping[str, str]] = None) -> str:
    role_key = str(role or "").strip()
    rel = _NUDGE_FILES.get(role_key)
    if not rel:
        raise KeyError(f"unknown nudge role: {role_key}")
    text = load_section(rel, key)
    if not variables:
        return text
    return _substitute(text, variables)


def _load_section_from(rel_paths: Sequence[str], key: str) -> str:
    needle = str(key or "").strip()
    for rel in rel_paths:
        sections = _sections(rel)
        if needle in sections:
            return sections[needle]
    raise KeyError(f"reply section not found: {needle}")


def _read_file(rel_path: str) -> str:
    rel = str(rel_path or "").strip().lstrip("/")
    if not rel or ".." in rel.split("/"):
        raise ValueError(f"invalid content path: {rel_path!r}")
    path = (_CORE_ROOT / rel).resolve()
    try:
        path.relative_to(_CORE_ROOT.resolve())
    except ValueError as exc:
        raise ValueError(f"content path escapes root: {rel_path!r}") from exc
    if not path.is_file():
        raise FileNotFoundError(f"content file missing: {rel}")
    return path.read_text(encoding="utf-8").strip() + "\n"


@lru_cache(maxsize=64)
def _sections(rel_path: str) -> Dict[str, str]:
    text = _read_file(rel_path)
    matches = list(_SECTION_RE.finditer(text))
    if not matches:
        return {}
    out: Dict[str, str] = {}
    for index, match in enumerate(matches):
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        out[match.group(1)] = text[start:end].strip()
    return out


def _substitute(text: str, variables: Mapping[str, str]) -> str:
    def repl(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in variables:
            raise KeyError(f"prompt variable missing: {{{{{name}}}}}")
        return str(variables[name])

    return _VAR_RE.sub(repl, text)

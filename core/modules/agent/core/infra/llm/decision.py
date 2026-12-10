"""Executor 共用：模型输出 → tool 调用或 reply。"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Tuple

from core.modules.agent.core.policy.conf import PLACEHOLDER_REPLIES

# 部分模型会输出 DSML / XML 风格工具调用，而不是约定的 JSON。
_INVOKE_NAME_RE = re.compile(
    r"""(?:invoke|tool_call)\s+name\s*=\s*["']([^"']+)["']""",
    re.IGNORECASE,
)
_PARAM_RE = re.compile(
    r"""parameter\s+name\s*=\s*["']([^"']+)["'][^>]*>\s*(.*?)\s*</""",
    re.IGNORECASE | re.DOTALL,
)
_MARKUP_TOOL_HINT_RE = re.compile(
    r"""(?:\|?\s*DSML\s*\|?|function_calls|<tool_call\b|</tool_call>|invoke\s+name\s*=)""",
    re.IGNORECASE,
)


def usable_reply(value: Any) -> str:
    reply = _strip_leaked_tool_markup(_strip_leaked_tool_json(str(value or "")))
    if not reply:
        return ""
    if reply in PLACEHOLDER_REPLIES:
        return ""
    if reply.startswith("<") and reply.endswith(">") and len(reply) < 40:
        return ""
    if '"tool"' in reply and '"arguments"' in reply:
        return ""
    if _MARKUP_TOOL_HINT_RE.search(reply):
        return ""
    return reply


def decision(text: str, tool_names: set[str]) -> Dict[str, Any]:
    raw = str(text or "").strip()
    for _start, _end, payload in iter_json_spans(raw):
        if not isinstance(payload, dict):
            continue
        tool = str(payload.get("tool") or payload.get("name") or "").strip()
        if not tool or tool in {"工具名", "<工具名>"}:
            continue
        arguments = payload.get("arguments")
        if arguments is None:
            arguments = {}
        if isinstance(arguments, dict):
            return {"tool": tool, "arguments": arguments}

    markup = _parse_markup_tool(raw)
    if markup is not None:
        return markup

    payload = json_object(raw)
    if isinstance(payload, dict):
        cleaned = usable_reply(payload.get("reply"))
        if cleaned:
            # P1 协议：reply 可携带 action / plan 伴生字段，透传给调用方
            out: Dict[str, Any] = {"reply": cleaned}
            for key in ("action", "plan"):
                if key in payload:
                    out[key] = payload[key]
            return out
        named = _tool_name_before_json(raw, tool_names)
        if named:
            return {"tool": named, "arguments": payload}

    cleaned = usable_reply(raw)
    if cleaned and not cleaned.startswith("{"):
        return {"reply": cleaned}
    return {}


def json_object(text: str) -> Any:
    spans = iter_json_spans(text)
    return spans[0][2] if spans else None


def iter_json_spans(text: str) -> List[Tuple[int, int, Any]]:
    """按花括号平衡扫描 JSON 对象，返回 (start, end, obj)。"""
    body = _strip_code_fence(text)
    out: List[Tuple[int, int, Any]] = []
    index = 0
    length = len(body)
    while index < length:
        if body[index] != "{":
            index += 1
            continue
        depth = 0
        in_string = False
        escape = False
        end = -1
        for cursor in range(index, length):
            char = body[cursor]
            if in_string:
                if escape:
                    escape = False
                elif char == "\\":
                    escape = True
                elif char == '"':
                    in_string = False
                continue
            if char == '"':
                in_string = True
                continue
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    end = cursor
                    break
        if end < 0:
            break
        loaded = _loads_json_chunk(body[index : end + 1])
        if isinstance(loaded, dict):
            out.append((index, end, loaded))
        index = end + 1
    return out


def _strip_leaked_tool_json(text: str) -> str:
    body = _strip_code_fence(text)
    if not body:
        return ""
    keep: List[str] = []
    cursor = 0
    for start, end, payload in iter_json_spans(body):
        tool = ""
        if isinstance(payload, dict):
            tool = str(payload.get("tool") or payload.get("name") or "").strip()
        if tool:
            keep.append(body[cursor:start])
            cursor = end + 1
    keep.append(body[cursor:])
    cleaned = "".join(keep)
    return "\n".join(line for line in cleaned.splitlines() if line.strip()).strip()


def _strip_leaked_tool_markup(text: str) -> str:
    """去掉 DSML / XML 风格工具调用残留；纯工具标记则清空。"""
    body = str(text or "").strip()
    if not body:
        return ""
    if not _MARKUP_TOOL_HINT_RE.search(body):
        return body
    # 有工具标记且几乎没有可读散文 → 整段作废
    without_tags = re.sub(r"<[^>\n]{0,200}>", " ", body)
    without_tags = re.sub(r"[|｜]+\s*DSML\s*[|｜]+", " ", without_tags, flags=re.I)
    prose = " ".join(without_tags.split())
    if len(prose) < 12:
        return ""
    # 混排：尝试去掉 invoke 块，保留前后文字
    cleaned = re.sub(
        r"(?:[|｜]*\s*DSML\s*[|｜]*.*?(?:calls|function_calls).*?)?(?:invoke|tool_call)\s+name\s*=\s*[\"'][^\"']+[\"'][\s\S]*?(?:</[^>]*invoke>|</tool_call>)",
        " ",
        body,
        flags=re.IGNORECASE,
    )
    cleaned = "\n".join(line for line in cleaned.splitlines() if line.strip()).strip()
    if _MARKUP_TOOL_HINT_RE.search(cleaned):
        return ""
    return cleaned


def _parse_markup_tool(text: str) -> Optional[Dict[str, Any]]:
    """把 DSML / XML invoke 收成约定的 tool 决策。"""
    body = str(text or "")
    if not _MARKUP_TOOL_HINT_RE.search(body):
        return None
    match = _INVOKE_NAME_RE.search(body)
    if not match:
        return None
    tool = match.group(1).strip()
    if not tool or tool in {"工具名", "<工具名>"}:
        return None
    arguments: Dict[str, Any] = {}
    for name, value in _PARAM_RE.findall(body):
        key = str(name).strip()
        if not key:
            continue
        arguments[key] = str(value).strip()
    return {"tool": tool, "arguments": arguments}


def _tool_name_before_json(text: str, tool_names: set[str]) -> str:
    brace = text.find("{")
    head = text if brace < 0 else text[:brace]
    found = ""
    for line in head.splitlines():
        name = line.strip().strip("`").strip()
        if name in tool_names:
            found = name
    return found


def _strip_code_fence(text: str) -> str:
    body = str(text or "").strip()
    if body.startswith("```"):
        body = body.strip("`")
        if body.lower().startswith("json"):
            body = body[4:]
        body = body.strip()
    return body


def _loads_json_chunk(chunk: str) -> Any:
    try:
        return json.loads(chunk)
    except json.JSONDecodeError:
        try:
            return json.loads(" ".join(chunk.splitlines()))
        except json.JSONDecodeError:
            return None

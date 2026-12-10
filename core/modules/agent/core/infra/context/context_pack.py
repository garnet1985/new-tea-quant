"""分层 context 打包：固定状态 + 会话摘要 + 近期原文 + 本轮工具清扫。

LLM compaction 由本机编排；走现有 Provider 补全（ntq 时官网计费）。
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from core.modules.agent.core.policy.conf import (
    COMPACT_CHAR_THRESHOLD,
    COMPACT_MAX_TOKENS,
    COMPACT_MSG_THRESHOLD,
    COMPACT_SUMMARY_MAX_CHARS,
    PRODUCT_PROVIDER_ID,
    SESSION_DIGEST_REPLY_CHARS,
    SESSION_DIGEST_TURNS,
    SESSION_DIGEST_USER_CHARS,
    SESSION_VERBATIM_TURNS,
    TOOL_RESULT_FAT_FIELD_MAX_CHARS,
    TOOL_RESULT_LIST_MAX_ITEMS,
    TOOL_RESULT_MSG_MAX_CHARS,
    WORKING_KEEP_TOOL_PAIRS,
)
from core.modules.agent.core.infra.memory.session_store import (
    context_block,
    session_directory,
)

logger = logging.getLogger(__name__)

_TOOL_RESULT_PREFIX = "工具结果："
_DONE_TOOLS_PREFIX = "已完成工具："
_TRIED_BOARD_PREFIX = "本轮已试工具："
_DONE_DIGEST_PER_ITEM = 120
_DONE_DIGEST_TOTAL = 800
_DONE_TRAILER = (
    "禁止无新信息地重复同一调用；下一步用 search_files / read_file / 写文件或直接 reply。"
)


def compact_summary_path(session_id: str) -> Path:
    return session_directory(session_id) / "compact_summary.md"


def load_compact_summary(session_id: str) -> str:
    path = compact_summary_path(session_id)
    if not path.is_file():
        return ""
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""


def save_compact_summary(session_id: str, text: str) -> None:
    body = str(text or "").strip()
    if len(body) > COMPACT_SUMMARY_MAX_CHARS:
        body = body[:COMPACT_SUMMARY_MAX_CHARS].rstrip() + "…"
    path = compact_summary_path(session_id)
    path.write_text(body + ("\n" if body else ""), encoding="utf-8")


def load_transcript_rows(session_id: str) -> List[Dict[str, Any]]:
    path = session_directory(session_id) / "transcript.jsonl"
    if not path.is_file():
        return []
    rows: List[Dict[str, Any]] = []
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(item, dict):
                rows.append(item)
    except OSError:
        return []
    return rows


def build_session_memory(
    session_id: str,
    *,
    verbatim_turns: int = SESSION_VERBATIM_TURNS,
    digest_turns: int = SESSION_DIGEST_TURNS,
) -> List[Dict[str, str]]:
    """B 会话摘要 + C 近期原文（不含 preamble/context_block）。"""
    rows = load_transcript_rows(session_id)
    if not rows:
        summary = load_compact_summary(session_id)
        if summary:
            return [
                {
                    "role": "system",
                    "content": "会话压缩摘要：\n" + summary,
                }
            ]
        return []

    v = max(0, int(verbatim_turns))
    d = max(0, int(digest_turns))
    verbatim = rows[-v:] if v else []
    older = rows[: -v] if v else rows
    if d and older:
        older = older[-d:]
    else:
        older = []

    out: List[Dict[str, str]] = []
    llm_summary = load_compact_summary(session_id)
    if llm_summary:
        out.append(
            {
                "role": "system",
                "content": "会话压缩摘要：\n" + llm_summary,
            }
        )
    elif older:
        digest = _extractive_digest(older)
        if digest:
            out.append(
                {
                    "role": "system",
                    "content": "更早对话摘要（抽取）：\n" + digest,
                }
            )

    for item in verbatim:
        user = str(item.get("user") or "").strip()
        reply = str(item.get("reply") or "").strip()
        if user:
            out.append({"role": "user", "content": user})
        if reply:
            out.append({"role": "assistant", "content": reply})
    return out


_FAT_STRING_KEYS = frozenset(
    {
        "content",
        "text",
        "body",
        "reply",
        "source",
        "strategy_py",
        "settings_py",
        "stdout",
        "stderr",
        "result",
    }
)
_FAT_LIST_KEYS = frozenset(
    {
        "opportunities",
        "entries",
        "rows",
        "strategies",
        "sections",
        "hits",
        "results",
        "citations",
        "sensitivity_rank",
    }
)


def _clip_fat_string(value: str, *, limit: int) -> str:
    text = str(value or "")
    cap = max(200, int(limit))
    if len(text) <= cap:
        return text
    return text[:cap].rstrip() + f"\n…(已截断，原长 {len(text)} 字)"


def slim_tool_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    """进模型前去掉工具 JSON 里的胖字段/长列表（保留 ok/error/关键摘要）。"""
    field_cap = max(200, int(TOOL_RESULT_FAT_FIELD_MAX_CHARS))
    list_cap = max(1, int(TOOL_RESULT_LIST_MAX_ITEMS))
    out: Dict[str, Any] = {}
    for key, value in payload.items():
        name = str(key)
        if name in _FAT_STRING_KEYS and isinstance(value, str):
            out[name] = _clip_fat_string(value, limit=field_cap)
            continue
        if name in _FAT_LIST_KEYS and isinstance(value, list):
            kept = value[:list_cap]
            out[name] = kept
            if len(value) > list_cap:
                out[f"{name}_truncated"] = True
                out[f"{name}_total"] = len(value)
            continue
        if isinstance(value, dict) and name in {"summary", "result", "data"}:
            # 一层嵌套也瘦字符串
            nested: Dict[str, Any] = {}
            for nk, nv in value.items():
                if str(nk) in _FAT_STRING_KEYS and isinstance(nv, str):
                    nested[str(nk)] = _clip_fat_string(nv, limit=field_cap)
                else:
                    nested[str(nk)] = nv
            out[name] = nested
            continue
        out[name] = value
    return out


def clip_tool_result_content(content: str) -> str:
    """工具观察入模：先瘦 JSON，再按硬顶截断。"""
    text = str(content or "")
    limit = max(500, int(TOOL_RESULT_MSG_MAX_CHARS))
    if text.startswith(_TOOL_RESULT_PREFIX):
        raw = text[len(_TOOL_RESULT_PREFIX) :].lstrip()
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            payload = None
        if isinstance(payload, dict):
            slim = slim_tool_payload(payload)
            text = _TOOL_RESULT_PREFIX + "\n" + json.dumps(slim, ensure_ascii=False)
    if len(text) <= limit:
        return text
    return text[:limit].rstrip() + "\n…(工具结果已截断)"


def compact_working_messages(
    messages: Sequence[Dict[str, str]],
    *,
    keep_tool_pairs: int = WORKING_KEEP_TOOL_PAIRS,
) -> List[Dict[str, str]]:
    """清扫本轮工具往返：保留 system 头 + 首个本轮 user + 最近 K 对工具。"""
    rows = [dict(m) for m in messages if isinstance(m, dict)]
    if not rows:
        return []

    head: List[Dict[str, str]] = []
    i = 0
    while i < len(rows) and str(rows[i].get("role") or "") == "system":
        head.append(rows[i])
        i += 1

    rest = rows[i:]
    if not rest:
        return head

    # 第一个非 system user 视为本轮用户原话（其后才是工具环）
    anchor_idx = 0
    for j, item in enumerate(rest):
        if str(item.get("role") or "") == "user" and not _is_tool_or_nudge(
            str(item.get("content") or "")
        ):
            anchor_idx = j
            break
    prefix = rest[: anchor_idx + 1]
    tail = rest[anchor_idx + 1 :]

    pairs, leftover = _split_pairs(tail)
    keep = max(0, int(keep_tool_pairs))
    dropped = pairs[:-keep] if keep and len(pairs) > keep else pairs[:0]
    kept = pairs[-keep:] if keep else []

    out = list(head) + list(prefix)
    if dropped:
        out.append({"role": "user", "content": _dropped_tools_note(dropped)})
    for pair in kept:
        out.extend(pair)
    out.extend(leftover)

    # 截断仍在场的工具结果；旧 how-to 注入只留标题，防上下文膨胀 → 官网空响应
    for item in out:
        if str(item.get("role") or "") != "user":
            continue
        content = str(item.get("content") or "")
        if content.startswith(_TOOL_RESULT_PREFIX):
            item["content"] = clip_tool_result_content(content)
        elif "### 注入说明书" in content and len(content) > 1_200:
            head, _, _rest = content.partition("### 注入说明书")
            item["content"] = (
                head.rstrip()
                + "\n### 注入说明书（正文已收起，勿再 read 同一 id）\n"
            )
    return out


def messages_over_budget(
    messages: Sequence[Dict[str, str]],
    *,
    msg_threshold: int = COMPACT_MSG_THRESHOLD,
    char_threshold: int = COMPACT_CHAR_THRESHOLD,
) -> bool:
    rows = [m for m in messages if isinstance(m, dict)]
    if len(rows) >= max(1, int(msg_threshold)):
        return True
    total = sum(len(str(m.get("content") or "")) for m in rows)
    return total >= max(1000, int(char_threshold))


def should_llm_compact(session_id: str, *, force: bool = False) -> bool:
    """是否值得打一次 LLM 会话摘要。"""
    if force:
        return True
    rows = load_transcript_rows(session_id)
    older_n = max(0, len(rows) - max(0, int(SESSION_VERBATIM_TURNS)))
    if older_n < 4:
        return False
    # 尚无落盘摘要，或更早轮次已经很多
    if not load_compact_summary(session_id):
        return True
    return older_n > int(SESSION_DIGEST_TURNS)


def maybe_llm_compact(
    session_id: str,
    *,
    provider_id: str,
    billing: Optional[Dict[str, Any]] = None,
    force: bool = False,
) -> bool:
    """用模型写会话摘要并落盘；失败返回 False（不阻断主对话）。"""
    if not should_llm_compact(session_id, force=force):
        return False
    rows = load_transcript_rows(session_id)
    block = context_block(session_id)
    older = rows[: -SESSION_VERBATIM_TURNS] if SESSION_VERBATIM_TURNS else rows
    digest_src = _extractive_digest(older)
    if not digest_src and not block:
        return False

    try:
        from core.modules.agent.core.infra.llm.complete import ask
        from core.modules.agent.core.infra.llm.prompt_loader import (
            load_prompt,
        )
    except Exception:
        logger.exception("llm compact import failed")
        return False

    system = load_prompt("infra/context/prompts/compact_system.md").rstrip()
    user = load_prompt(
        "infra/context/prompts/compact_user.md",
        variables={
            "state": block or "（无）",
            "digest": digest_src or "（无）",
        },
    ).rstrip()
    try:
        summary = ask(
            [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            provider_id=provider_id,
            max_tokens=COMPACT_MAX_TOKENS,
            # 官网协议仍走 navigate；本地电表标 compact，便于和分流区分
            ntq_phase="navigate" if provider_id == PRODUCT_PROVIDER_ID else "local",
            ntq_intent=None,
            trace_intent="compact",
            billing=billing,
        )
    except Exception:
        logger.exception("llm compact ask failed")
        return False
    text = str(summary or "").strip()
    if not text:
        return False
    save_compact_summary(session_id, text)
    return True


def extractive_digest(rows: Sequence[Dict[str, Any]]) -> str:
    """公开：从 transcript 行生成抽取式摘要。"""
    return _extractive_digest(rows)


def _extractive_digest(rows: Sequence[Dict[str, Any]]) -> str:
    lines: List[str] = []
    u_lim = max(20, int(SESSION_DIGEST_USER_CHARS))
    r_lim = max(20, int(SESSION_DIGEST_REPLY_CHARS))
    for item in rows:
        user = _one_line(str(item.get("user") or ""), u_lim)
        reply = _one_line(str(item.get("reply") or ""), r_lim)
        if not user and not reply:
            continue
        bit = "- "
        if user:
            bit += f"用户：{user}"
        if reply:
            bit += (" / " if user else "") + f"助手：{reply}"
        lines.append(bit)
    return "\n".join(lines).strip()


def _one_line(text: str, limit: int) -> str:
    s = re.sub(r"\s+", " ", str(text or "").strip())
    if len(s) <= limit:
        return s
    return s[: limit - 1].rstrip() + "…"


def _is_tool_or_nudge(content: str) -> bool:
    c = str(content or "")
    if (
        c.startswith(_TOOL_RESULT_PREFIX)
        or c.startswith(_DONE_TOOLS_PREFIX)
        or c.startswith(_TRIED_BOARD_PREFIX)
    ):
        return True
    # nudges / heal prompts are synthetic user turns
    if c.startswith("工具") and "结果" in c[:20]:
        return True
    if "### 注入说明书" in c or c.startswith("写盘/校验/开跑已被拦住"):
        return True
    if "系统已按短目录选中" in c or "上一轮模型没有返回内容" in c:
        return True
    return False


def strip_tried_board(messages: Sequence[Dict[str, str]]) -> List[Dict[str, str]]:
    """去掉旧的已试板，便于每步重写。"""
    out: List[Dict[str, str]] = []
    for item in messages:
        if not isinstance(item, dict):
            continue
        if str(item.get("content") or "").startswith(_TRIED_BOARD_PREFIX):
            continue
        out.append(dict(item))
    return out


def build_tried_board(
    tried_briefs: Dict[str, str],
    *,
    max_items: int = 12,
) -> Optional[Dict[str, str]]:
    """给模型看的本轮已试清单（审查材料，非闸门）。"""
    if not tried_briefs:
        return None
    items = list(tried_briefs.items())
    keep = max(1, int(max_items))
    if len(items) > keep:
        items = items[-keep:]
    lines: List[str] = []
    for fp, brief in items:
        tool = str(fp).split("|", 1)[0].strip() or "工具"
        detail = str(brief or "").strip()
        lines.append(f"- {tool}: {detail}" if detail else f"- {tool}")
    body = (
        _TRIED_BOARD_PREFIX
        + "\n"
        + "\n".join(lines)
        + "\n选工具前先核对上表；表中已出现过的 tool+参数禁止无新信息地再调，"
        "应换 search_files / read_file / 写改或直接 reply。"
    )
    return {"role": "user", "content": body}


def _split_pairs(
    tail: Sequence[Dict[str, str]],
) -> Tuple[List[List[Dict[str, str]]], List[Dict[str, str]]]:
    pairs: List[List[Dict[str, str]]] = []
    leftover: List[Dict[str, str]] = []
    i = 0
    items = list(tail)
    while i < len(items):
        a = items[i]
        if (
            i + 1 < len(items)
            and str(a.get("role") or "") == "assistant"
            and str(items[i + 1].get("role") or "") == "user"
        ):
            pairs.append([a, items[i + 1]])
            i += 2
            continue
        leftover.append(a)
        i += 1
    return pairs, leftover


def _dropped_tools_note(pairs: Sequence[Sequence[Dict[str, str]]]) -> str:
    """清扫笔记：工具名 + 短摘要，避免模型失忆后再 list_dir。"""
    lines: List[str] = []
    total = 0
    for pair in pairs:
        name = _tool_name_from_pair(pair) or "工具"
        digest = _tool_outcome_digest(pair)
        bit = f"{name}：{digest}" if digest else name
        if len(bit) > _DONE_DIGEST_PER_ITEM:
            bit = bit[: _DONE_DIGEST_PER_ITEM - 1].rstrip() + "…"
        if total + len(bit) > _DONE_DIGEST_TOTAL and lines:
            lines.append("…")
            break
        lines.append(bit)
        total += len(bit)
    body = "；".join(lines) if lines else f"{len(pairs)} 步"
    return f"{_DONE_TOOLS_PREFIX}{body}。{_DONE_TRAILER}"


def _tool_name_from_pair(pair: Sequence[Dict[str, str]]) -> str:
    if not pair:
        return ""
    raw = str(pair[0].get("content") or "")
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        payload = None
    if isinstance(payload, dict):
        tool = str(payload.get("tool") or "").strip()
        if tool:
            return tool
    if len(pair) > 1:
        body = str(pair[1].get("content") or "")
        m = re.search(r'"tool"\s*:\s*"([^"]+)"', body)
        if m:
            return m.group(1)
    return ""


def _tool_names_from_pairs(pairs: Sequence[Sequence[Dict[str, str]]]) -> List[str]:
    names: List[str] = []
    for pair in pairs:
        name = _tool_name_from_pair(pair)
        if name:
            names.append(name)
    seen = set()
    out: List[str] = []
    for n in names:
        if n in seen:
            continue
        seen.add(n)
        out.append(n)
    return out


def _parse_tool_result_payload(pair: Sequence[Dict[str, str]]) -> Optional[Dict[str, Any]]:
    if len(pair) < 2:
        return None
    body = str(pair[1].get("content") or "")
    if not body.startswith(_TOOL_RESULT_PREFIX):
        return None
    raw = body[len(_TOOL_RESULT_PREFIX) :].lstrip()
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        return None
    return payload if isinstance(payload, dict) else None


def _tool_outcome_digest(pair: Sequence[Dict[str, str]]) -> str:
    payload = _parse_tool_result_payload(pair)
    if not payload:
        return ""
    tool = _tool_name_from_pair(pair)
    if tool == "list_dir":
        path = str(payload.get("path") or "").strip() or "?"
        try:
            count = int(payload.get("count"))
        except (TypeError, ValueError):
            count = None
        entries = payload.get("entries")
        names: List[str] = []
        if isinstance(entries, list):
            for row in entries[:6]:
                if not isinstance(row, dict):
                    continue
                name = str(row.get("name") or "").strip()
                if not name:
                    continue
                kind = str(row.get("kind") or "").strip()
                names.append(f"{name}/" if kind == "dir" else name)
        bits = [f"path={path}"]
        if count is not None:
            bits.append(f"count={count}")
        if names:
            bits.append("例: " + ",".join(names))
        if payload.get("ok") is False:
            err = str(payload.get("error") or "").strip()
            bits.append(f"error={err}" if err else "ok=false")
        return " ".join(bits)

    parts: List[str] = []
    if "ok" in payload:
        parts.append(f"ok={payload.get('ok')}")
    err = str(payload.get("error") or "").strip()
    if err:
        parts.append(f"error={_one_line(err, 40)}")
    status = str(payload.get("status") or "").strip()
    if status:
        parts.append(f"status={status}")
    for key in ("key", "path", "task_id", "version_id"):
        val = payload.get(key)
        if val is None or val == "":
            continue
        parts.append(f"{key}={_one_line(str(val), 36)}")
        break
    return " ".join(parts)

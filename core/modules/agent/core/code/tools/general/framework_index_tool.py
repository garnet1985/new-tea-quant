"""lookup_framework_index：远端优先，本地走 NtqKnowledge。"""

from __future__ import annotations

from typing import Any, Dict

from core.modules.ntq_knowledge import NtqKnowledge


def lookup_framework_index(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """按问题匹配框架索引；优先官网索引，失败则本机。"""
    args = arguments if isinstance(arguments, dict) else {}
    extra = set(args) - {"query", "limit"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}
    query = args.get("query")
    limit = args.get("limit")

    remote_entries = None
    remote_note = None
    version = None
    remote = _try_remote()
    if remote and remote.get("ok"):
        remote_entries = remote.get("entries")
        version = remote.get("version")
        if not remote_entries:
            remote_note = "远端索引为空，已改用本地"
            remote_entries = None
    elif remote and remote.get("error"):
        remote_note = str(remote.get("error"))

    out = NtqKnowledge.lookup_index(
        query if isinstance(query, str) else "",
        limit=None if limit is None else limit,
        remote_entries=remote_entries,
    )
    if version is not None:
        out["version"] = version
    if remote_note and out.get("source") == "local":
        out["fallback_from_remote"] = remote_note
    if out.get("ok"):
        out["note"] = (
            "框架「怎么算 / 在哪实现」导航。命中后用 search_wiki 打开 wiki 字段；"
            "需要源码细节再 read_file。详细说明书以 ntq_knowledge wiki 为准。"
        )
    return out


def _try_remote() -> Dict[str, Any] | None:
    try:
        from userspace.modules.ntq_external.gate import is_enabled as ntq_enabled
        from userspace.modules.ntq_external.ai.framework_index import (
            fetch_framework_index,
        )

        if not ntq_enabled():
            return None
    except Exception:
        return None
    try:
        return fetch_framework_index()
    except Exception as exc:
        return {"ok": False, "error": f"{type(exc).__name__}: {exc}"}

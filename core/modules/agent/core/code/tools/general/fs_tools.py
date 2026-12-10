"""只读文件：userspace / 模块契约文档 / core 源码（``root`` 分支）。"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from core.modules.agent.contracts import AgentError
from core.modules.agent.core.code.policy.agent_policy import resolve_user_read_path
from core.modules.agent.core.code.policy.conf import (
    READ_FILE_MAX_CHARS,
    SEARCH_FILES_MAX_HITS,
    SEARCH_FILES_MAX_LINE_CHARS,
)
from core.modules.agent.core.code.tools.general.core_code_tools import core_code
from core.modules.agent.core.code.tools.general.fs_read_cache import (
    cache_get,
    cache_put,
    normalize_userspace_rel,
)
from core.modules.agent.core.code.tools.general.module_docs_tools import module_docs

_TEXT_SUFFIXES = frozenset(
    {
        ".py",
        ".md",
        ".txt",
        ".yaml",
        ".yml",
        ".json",
        ".toml",
        ".csv",
        ".ini",
        ".cfg",
    }
)

_ROOT_ALIASES = {
    "userspace": "userspace",
    "user": "userspace",
    "module_doc": "module_doc",
    "module_docs": "module_doc",
    "doc": "module_doc",
    "docs": "module_doc",
    "core": "core",
    "code": "core",
}


def _norm_root(raw: Any) -> str | Dict[str, Any]:
    key = str(raw or "userspace").strip().lower() or "userspace"
    root = _ROOT_ALIASES.get(key)
    if not root:
        return {
            "ok": False,
            "error": (
                f"未知 root={key!r}。"
                "可选: userspace | module_doc | core"
            ),
        }
    return root


def list_dir(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """列目录。``root=userspace``（默认）或 ``module_doc``（须 module）。"""
    args = dict(arguments or {})
    root = _norm_root(args.pop("root", None))
    if isinstance(root, dict):
        return root
    if root == "module_doc":
        extra = set(args) - {"module"}
        if extra:
            return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}
        return module_docs({"action": "list", "module": args.get("module")})
    if root == "core":
        return {
            "ok": False,
            "error": "root=core 不支持 list_dir；请用 search_files root=core",
        }

    extra = set(args) - {"path"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}
    rel_raw = args.get("path", "strategies")
    if not isinstance(rel_raw, str):
        return {"ok": False, "error": "path 须为字符串"}
    rel = normalize_userspace_rel(rel_raw, default="strategies") or "strategies"
    cached = cache_get("list_dir", rel)
    if cached is not None:
        return cached
    try:
        folder = resolve_user_read_path(rel)
    except AgentError as exc:
        return {"ok": False, "error": str(exc)}
    if not folder.is_dir():
        return {"ok": False, "error": f"目录不存在: {rel}"}
    entries: List[Dict[str, Any]] = []
    try:
        children = sorted(folder.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
    except OSError as exc:
        return {"ok": False, "error": f"无法列出目录: {exc}"}
    for child in children[:200]:
        name = child.name
        if name.startswith(".") or name == "__pycache__":
            continue
        kind = "dir" if child.is_dir() else "file"
        entries.append({"name": name, "kind": kind, "path": f"{rel}/{name}"})
    result = {
        "ok": True,
        "root": "userspace",
        "path": rel,
        "entries": entries,
        "count": len(entries),
        "note": "只读一层。接着可用 read_file 或 search_files。",
    }
    cache_put("list_dir", rel, result)
    return result


def search_files(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """按子串搜文件。``root=userspace|module_doc|core``。"""
    args = dict(arguments or {})
    root = _norm_root(args.pop("root", None))
    if isinstance(root, dict):
        return root
    if root == "module_doc":
        extra = set(args) - {"query", "module"}
        if extra:
            return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}
        return module_docs(
            {
                "action": "search",
                "query": args.get("query"),
                "module": args.get("module"),
            }
        )
    if root == "core":
        extra = set(args) - {"query", "module"}
        if extra:
            return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}
        return core_code(
            {
                "action": "search",
                "query": args.get("query"),
                "module": args.get("module"),
            }
        )

    extra = set(args) - {"query", "path", "glob"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}
    query = args.get("query")
    if not isinstance(query, str) or not query.strip():
        return {"ok": False, "error": "query 不能为空"}
    query = query.strip()
    if len(query) > 120:
        return {"ok": False, "error": "query 最多 120 个字符"}
    root_rel = args.get("path") or "strategies"
    if not isinstance(root_rel, str) or not root_rel.strip():
        return {"ok": False, "error": "path 须为非空字符串"}
    root_rel = root_rel.strip().strip("/")
    glob_pat = args.get("glob") or "*.py"
    if not isinstance(glob_pat, str) or not glob_pat.strip():
        return {"ok": False, "error": "glob 须为字符串"}
    glob_pat = glob_pat.strip()
    try:
        root_path = resolve_user_read_path(root_rel)
    except AgentError as exc:
        return {"ok": False, "error": str(exc)}
    if not root_path.is_dir():
        return {"ok": False, "error": f"目录不存在: {root_rel}"}

    hits: List[Dict[str, Any]] = []
    truncated = False
    try:
        candidates = sorted(root_path.rglob(glob_pat))
    except OSError as exc:
        return {"ok": False, "error": f"搜索失败: {exc}"}
    for path in candidates:
        if not path.is_file():
            continue
        if path.suffix.lower() not in _TEXT_SUFFIXES and glob_pat == "*.py":
            continue
        if any(part in {"__pycache__", ".git"} for part in path.parts):
            continue
        try:
            resolve_user_read_path(_rel_under_userspace(path))
        except AgentError:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for i, line in enumerate(text.splitlines(), start=1):
            if query not in line:
                continue
            rel = _rel_under_userspace(path)
            snippet = line.strip()
            if len(snippet) > SEARCH_FILES_MAX_LINE_CHARS:
                snippet = snippet[: SEARCH_FILES_MAX_LINE_CHARS] + "…"
            hits.append({"path": rel, "line": i, "text": snippet})
            if len(hits) >= SEARCH_FILES_MAX_HITS:
                truncated = True
                break
        if truncated:
            break
    return {
        "ok": True,
        "root": "userspace",
        "query": query,
        "path": root_rel,
        "glob": glob_pat,
        "hits": hits,
        "count": len(hits),
        "truncated": truncated,
        "note": "只读匹配行。改文件前先 read_file 看全文上下文。",
    }


def read_file(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """读文件。``root=userspace|module_doc|core``。"""
    args = dict(arguments or {})
    root = _norm_root(args.pop("root", None))
    if isinstance(root, dict):
        return root
    if root == "module_doc":
        extra = set(args) - {"module", "path"}
        if extra:
            return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}
        return module_docs(
            {
                "action": "read",
                "module": args.get("module"),
                "path": args.get("path"),
            }
        )
    if root == "core":
        extra = set(args) - {"module", "path", "start_line", "end_line"}
        if extra:
            return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}
        return core_code(
            {
                "action": "read",
                "module": args.get("module"),
                "path": args.get("path"),
                "start_line": args.get("start_line"),
                "end_line": args.get("end_line"),
            }
        )

    extra = set(args) - {"path", "max_chars", "start_line"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}
    rel_raw = args.get("path")
    if not isinstance(rel_raw, str) or not rel_raw.strip():
        return {"ok": False, "error": "path 不能为空"}
    rel = normalize_userspace_rel(rel_raw)
    max_chars = args.get("max_chars", READ_FILE_MAX_CHARS)
    if isinstance(max_chars, bool) or not isinstance(max_chars, int) or max_chars < 1:
        return {"ok": False, "error": "max_chars 须为正整数"}
    max_chars = min(max_chars, READ_FILE_MAX_CHARS)
    start_line = args.get("start_line", 1)
    if isinstance(start_line, bool) or not isinstance(start_line, int) or start_line < 1:
        return {"ok": False, "error": "start_line 须为正整数"}
    cache_key = f"{rel}|{start_line}|{max_chars}"
    cached = cache_get("read_file", cache_key)
    if cached is not None:
        return cached
    try:
        path = resolve_user_read_path(rel)
    except AgentError as exc:
        return {"ok": False, "error": str(exc)}
    if not path.is_file():
        return {"ok": False, "error": f"文件不存在: {rel}"}
    if path.suffix.lower() not in _TEXT_SUFFIXES and path.suffix:
        return {"ok": False, "error": f"不支持的文件类型: {path.suffix}"}
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return {"ok": False, "error": f"无法读取: {exc}"}
    lines = text.splitlines(keepends=True)
    if start_line > len(lines) and lines:
        return {"ok": False, "error": f"start_line 超出文件行数 ({len(lines)})"}
    sliced = "".join(lines[start_line - 1 :]) if lines else text
    truncated = len(sliced) > max_chars
    body = sliced[:max_chars]
    result = {
        "ok": True,
        "root": "userspace",
        "path": rel,
        "start_line": start_line,
        "total_lines": len(lines),
        "chars": len(body),
        "truncated": truncated,
        "content": body,
        "note": "只读。要改策略/标签请用对应 ops 工具。",
    }
    cache_put("read_file", cache_key, result)
    return result


def _rel_under_userspace(path: Path) -> str:
    from core.infra.project_context import ProjectContext

    root = ProjectContext.path.get_userspace_root().resolve()
    resolved = path.resolve()
    return resolved.relative_to(root).as_posix()

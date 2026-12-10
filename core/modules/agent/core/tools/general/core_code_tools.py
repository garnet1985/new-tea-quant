"""core_code：合并 search / read 核心源码（传参 action）。"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from core.modules.agent.core.policy.conf import (
    READ_FILE_MAX_CHARS,
    SEARCH_FILES_MAX_HITS,
    SEARCH_FILES_MAX_LINE_CHARS,
)

# …/tools/general → parents[5]=core（仓库 core/）
_CORE_ROOT = Path(__file__).resolve().parents[5]
_MODULES_ROOT = _CORE_ROOT / "modules"
_INFRA_ROOT = _CORE_ROOT / "infra"

_CODE_SUFFIXES = frozenset({".py"})
_SKIP_DIR_NAMES = frozenset(
    {".git", "__pycache__", ".venv", "venv", "node_modules", ".mypy_cache", ".pytest_cache"}
)
_MAX_READ_LINES = 120
_MAX_READ_CHARS = min(READ_FILE_MAX_CHARS, 24_000)

_ACTION_ALIASES: Dict[str, str] = {
    "search": "search",
    "find": "search",
    "read": "read",
    "get": "read",
}

CORE_CODE_ACTIONS = frozenset({"search", "read"})


def core_code(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """统一核心源码只读。``action``: search | read。"""
    args = dict(arguments or {})
    raw = args.pop("action", None)
    action_key = str(raw or "").strip().lower()
    if not action_key:
        return {
            "ok": False,
            "error": (
                "缺少 action。"
                f"可选: {', '.join(sorted(CORE_CODE_ACTIONS))}"
            ),
        }
    canonical = _ACTION_ALIASES.get(action_key)
    if not canonical:
        return {
            "ok": False,
            "error": (
                f"未知 action={action_key!r}。"
                f"可选: {', '.join(sorted(CORE_CODE_ACTIONS))}"
            ),
        }
    if canonical == "search":
        out = _search_core_code(args)
    else:
        out = _read_core_code(args)
    if isinstance(out, dict) and out.get("ok"):
        out = dict(out)
        out.setdefault("action", canonical)
    return out


def _search_core_code(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """在 core/modules/<module> 或 core/infra 内按关键字搜 .py（可限定 module）。"""
    args = arguments if isinstance(arguments, dict) else {}
    extra = set(args) - {"query", "module"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}
    query = args.get("query")
    if not isinstance(query, str) or not query.strip():
        return {"ok": False, "error": "query 不能为空"}
    query = query.strip()
    if len(query) > 120:
        return {"ok": False, "error": "query 最多 120 个字符"}

    only = ""
    if args.get("module") is not None:
        only = _norm_module(args.get("module"))
        if not only:
            return {"ok": False, "error": "module 无效（如 market_rules、strategy、infra）"}

    tokens = [t for t in query.split() if t]
    scored: List[Tuple[int, Dict[str, Any]]] = []
    for mod, root in _iter_roots(only):
        for path in _iter_py_files(root):
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            rel = path.relative_to(root).as_posix()
            for i, line in enumerate(text.splitlines(), start=1):
                score = _line_score(line, query, tokens)
                if score <= 0:
                    continue
                snippet = line.strip()
                if len(snippet) > SEARCH_FILES_MAX_LINE_CHARS:
                    snippet = snippet[:SEARCH_FILES_MAX_LINE_CHARS] + "…"
                scored.append(
                    (
                        score,
                        {
                            "module": mod,
                            "path": rel,
                            "line": i,
                            "text": snippet,
                        },
                    )
                )
    scored.sort(
        key=lambda row: (-row[0], row[1]["module"], row[1]["path"], row[1]["line"])
    )
    truncated = len(scored) > SEARCH_FILES_MAX_HITS
    hits = [hit for _s, hit in scored[:SEARCH_FILES_MAX_HITS]]
    return {
        "ok": True,
        "query": query,
        "hits": hits,
        "count": len(hits),
        "truncated": truncated,
        "note": (
            "核心实现检索。先 wiki/模块文档；这里只作实现证据。"
            "对外仍用产品口吻，除非用户明确要代码组织。"
        ),
    }


def _read_core_code(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """读取某模块下一段 .py（默认最多 120 行）。path 相对模块根，如 facade.py。"""
    args = arguments if isinstance(arguments, dict) else {}
    extra = set(args) - {"module", "path", "start_line", "end_line"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}
    module = _norm_module(args.get("module"))
    if not module:
        return {"ok": False, "error": "module 不能为空（如 market_rules）"}
    raw_path = args.get("path")
    if not isinstance(raw_path, str) or not raw_path.strip():
        return {"ok": False, "error": "path 不能为空（相对模块根的 .py）"}
    root = _module_root(module)
    if root is None:
        return {"ok": False, "error": f"模块不存在或不在白名单: {module}"}
    resolved = _resolve_code_path(root, raw_path.strip())
    if resolved is None:
        return {"ok": False, "error": f"找不到或不可读: {raw_path.strip()}（仅 .py）"}
    rel, path = resolved
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as exc:
        return {"ok": False, "error": str(exc)}

    start = _opt_line(args.get("start_line"), default=1)
    end = _opt_line(args.get("end_line"), default=0)
    if start < 1:
        start = 1
    if end <= 0:
        end = min(len(lines), start + _MAX_READ_LINES - 1)
    if end < start:
        return {"ok": False, "error": "end_line 须 ≥ start_line"}
    if end - start + 1 > _MAX_READ_LINES:
        end = start + _MAX_READ_LINES - 1
    chunk = lines[start - 1 : end]
    text = "\n".join(chunk)
    truncated = False
    if len(text) > _MAX_READ_CHARS:
        text = text[:_MAX_READ_CHARS] + "\n…"
        truncated = True
    if end < len(lines) and not truncated:
        truncated = end - start + 1 >= _MAX_READ_LINES or end < len(lines)
    return {
        "ok": True,
        "module": module,
        "path": rel,
        "start_line": start,
        "end_line": min(end, len(lines)),
        "total_lines": len(lines),
        "content": text,
        "truncated": truncated or end < len(lines),
        "note": "核心代码片段只读。优先用模块文档；对外少甩内部类名，除非用户问实现。",
    }


def _norm_module(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    name = value.strip().lstrip("/").replace("\\", "/")
    if "/" in name or ".." in name or not name:
        return ""
    if not all(ch.isalnum() or ch == "_" for ch in name):
        return ""
    return name


def _module_root(module: str) -> Optional[Path]:
    if module == "infra":
        root = _INFRA_ROOT.resolve()
        return root if root.is_dir() else None
    root = (_MODULES_ROOT / module).resolve()
    try:
        root.relative_to(_MODULES_ROOT.resolve())
    except ValueError:
        return None
    if not root.is_dir():
        return None
    return root


def _iter_roots(only: str) -> List[Tuple[str, Path]]:
    if only:
        root = _module_root(only)
        return [(only, root)] if root is not None else []
    out: List[Tuple[str, Path]] = []
    base = _MODULES_ROOT.resolve()
    if base.is_dir():
        for path in sorted(base.iterdir()):
            if path.is_dir() and not path.name.startswith(".") and path.name != "__pycache__":
                out.append((path.name, path.resolve()))
    infra = _INFRA_ROOT.resolve()
    if infra.is_dir():
        out.append(("infra", infra))
    return out


def _iter_py_files(root: Path):
    for path in sorted(root.rglob("*.py")):
        if any(part in _SKIP_DIR_NAMES for part in path.parts):
            continue
        if path.suffix.lower() not in _CODE_SUFFIXES:
            continue
        try:
            path.relative_to(root.resolve())
        except ValueError:
            continue
        yield path


def _resolve_code_path(root: Path, raw: str) -> Optional[Tuple[str, Path]]:
    name = raw.lstrip("/").replace("\\", "/")
    if ".." in name.split("/"):
        return None
    path = (root / name).resolve()
    try:
        path.relative_to(root.resolve())
    except ValueError:
        return None
    if not path.is_file() or path.suffix.lower() not in _CODE_SUFFIXES:
        return None
    if any(part in _SKIP_DIR_NAMES for part in path.parts):
        return None
    return path.relative_to(root.resolve()).as_posix(), path


def _line_score(line: str, query: str, tokens: Sequence[str]) -> int:
    low = line.lower()
    if query in line or query.lower() in low:
        return 100 + len(tokens)
    if len(tokens) <= 1:
        return 0
    score = 0
    for token in tokens:
        if token in line or token.lower() in low:
            score += 1
    return score


def _opt_line(value: Any, *, default: int) -> int:
    if value is None or value == "":
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default

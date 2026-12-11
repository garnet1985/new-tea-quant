"""module_docs：合并 list / search / read 模块契约文档（传参 action）。"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from core.modules.agent.core.policy.conf import (
    READ_FILE_MAX_CHARS,
    SEARCH_FILES_MAX_HITS,
    SEARCH_FILES_MAX_LINE_CHARS,
)

# …/core/modules/agent/core/tools/general → parents[4]=core/modules
_CORE_MODULES = Path(__file__).resolve().parents[4]

_ALLOWED_DOC_NAMES = frozenset(
    {
        "API.md",
        "USER_GUIDE.md",
        "DECISIONS.md",
        "ARCHITECTURE.md",
        "README.md",
    }
)

_ACTION_ALIASES: Dict[str, str] = {
    "list": "list",
    "ls": "list",
    "search": "search",
    "find": "search",
    "read": "read",
    "get": "read",
}

MODULE_DOCS_ACTIONS = frozenset({"list", "search", "read"})


def module_docs(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """统一模块契约文档。``action``: list | search | read。"""
    args = dict(arguments or {})
    raw = args.pop("action", None)
    action_key = str(raw or "").strip().lower()
    if not action_key:
        return {
            "ok": False,
            "error": (
                "缺少 action。"
                f"可选: {', '.join(sorted(MODULE_DOCS_ACTIONS))}"
            ),
        }
    canonical = _ACTION_ALIASES.get(action_key)
    if not canonical:
        return {
            "ok": False,
            "error": (
                f"未知 action={action_key!r}。"
                f"可选: {', '.join(sorted(MODULE_DOCS_ACTIONS))}"
            ),
        }
    if canonical == "list":
        out = _list_module_docs(args)
    elif canonical == "search":
        out = _search_module_docs(args)
    else:
        out = _read_module_doc(args)
    if isinstance(out, dict) and out.get("ok"):
        out = dict(out)
        out.setdefault("action", canonical)
    return out


def _list_module_docs(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """列出某模块可读的文档文件（试点：模块文档 SSOT）。"""
    args = arguments if isinstance(arguments, dict) else {}
    extra = set(args) - {"module"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}
    module = _norm_module(args.get("module"))
    if not module:
        return {"ok": False, "error": "module 不能为空（如 market_rules）"}
    root = _module_root(module)
    if root is None:
        return {"ok": False, "error": f"模块不存在: {module}"}
    files = _doc_files(root)
    return {
        "ok": True,
        "module": module,
        "docs": [{"path": rel, "chars": path.stat().st_size} for rel, path in files],
        "count": len(files),
        "note": "App 问题仍优先 agent wiki；这里是模块契约文档兜底。",
    }


def _read_module_doc(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """读取模块文档全文（截断）。path 如 USER_GUIDE.md 或 docs/USER_GUIDE.md / API.md。"""
    args = arguments if isinstance(arguments, dict) else {}
    extra = set(args) - {"module", "path"}
    if extra:
        return {"ok": False, "error": f"不支持的参数: {', '.join(sorted(extra))}"}
    module = _norm_module(args.get("module"))
    if not module:
        return {"ok": False, "error": "module 不能为空"}
    raw_path = args.get("path")
    if not isinstance(raw_path, str) or not raw_path.strip():
        return {"ok": False, "error": "path 不能为空（如 USER_GUIDE.md 或 API.md）"}
    root = _module_root(module)
    if root is None:
        return {"ok": False, "error": f"模块不存在: {module}"}
    resolved = _resolve_doc(root, raw_path.strip(), module=module)
    if resolved is None:
        return {
            "ok": False,
            "error": f"不允许或找不到文档: {raw_path.strip()}（仅 API.md / docs 下白名单 md）",
        }
    rel, path = resolved
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return {"ok": False, "error": str(exc)}
    truncated = False
    if len(text) > READ_FILE_MAX_CHARS:
        text = text[:READ_FILE_MAX_CHARS] + "\n…\n"
        truncated = True
    return {
        "ok": True,
        "module": module,
        "path": rel,
        "content": text,
        "truncated": truncated,
        "note": "模块文档只读。与过时 wiki 冲突时采模块契约事实，对外仍用产品口吻作答。",
    }


def _search_module_docs(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """在各模块白名单文档内按子串搜索（可限定 module）。"""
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
    only = _norm_module(args.get("module")) if args.get("module") is not None else ""
    if args.get("module") is not None and not only:
        return {"ok": False, "error": "module 无效"}

    tokens = [t for t in query.split() if t]
    scored: List[Tuple[int, Dict[str, Any]]] = []
    modules = [only] if only else _list_module_ids()
    for mod in modules:
        root = _module_root(mod)
        if root is None:
            continue
        for rel, path in _doc_files(root):
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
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
    hits = [hit for _score, hit in scored[:SEARCH_FILES_MAX_HITS]]
    return {
        "ok": True,
        "query": query,
        "hits": hits,
        "count": len(hits),
        "truncated": truncated,
        "note": "模块契约文档检索。App 用法优先 search_knowledge(scope=wiki)。",
    }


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
    root = (_CORE_MODULES / module).resolve()
    try:
        root.relative_to(_CORE_MODULES.resolve())
    except ValueError:
        return None
    if not root.is_dir():
        return None
    return root


def _list_module_ids() -> List[str]:
    base = _CORE_MODULES.resolve()
    if not base.is_dir():
        return []
    out: List[str] = []
    for path in sorted(base.iterdir()):
        if path.is_dir() and not path.name.startswith("."):
            out.append(path.name)
    return out


def _doc_files(root: Path) -> List[Tuple[str, Path]]:
    found: List[Tuple[str, Path]] = []
    api = root / "API.md"
    if api.is_file():
        found.append(("API.md", api))
    docs = root / "docs"
    if docs.is_dir():
        for path in sorted(docs.iterdir()):
            if path.is_file() and path.name in _ALLOWED_DOC_NAMES:
                found.append((f"docs/{path.name}", path))
    readme = root / "README.md"
    if readme.is_file():
        found.append(("README.md", readme))
    return found


def _resolve_doc(root: Path, raw: str, module: str = "") -> Optional[Tuple[str, Path]]:
    """解析模块文档路径；白名单 = 静态五个 + wiki 薄入口 canonical 指针目标。

    canonical 目标是语料 SSOT 声明的受控集合（CI 自检存在性），
    对模型放行无害且让 worker 也能读到主题短卡。
    """
    name = raw.lstrip("/").replace("\\", "/")
    if ".." in name.split("/"):
        return None
    canonical = _module_canonical_paths(module)
    if name in canonical:
        path = root / name
        if path.is_file():
            path = path.resolve()
            try:
                path.relative_to(root.resolve())
            except ValueError:
                return None
            return name, path
    candidates = {
        "API.md": root / "API.md",
        "README.md": root / "README.md",
        "USER_GUIDE.md": root / "docs" / "USER_GUIDE.md",
        "docs/USER_GUIDE.md": root / "docs" / "USER_GUIDE.md",
        "DECISIONS.md": root / "docs" / "DECISIONS.md",
        "docs/DECISIONS.md": root / "docs" / "DECISIONS.md",
        "ARCHITECTURE.md": root / "docs" / "ARCHITECTURE.md",
        "docs/ARCHITECTURE.md": root / "docs" / "ARCHITECTURE.md",
    }
    path = candidates.get(name)
    if path is None or not path.is_file():
        # allow bare docs/X.md if X in allowlist
        if name.startswith("docs/"):
            base = Path(name).name
            if base in _ALLOWED_DOC_NAMES:
                path = root / "docs" / base
    if path is None or not path.is_file():
        return None
    path = path.resolve()
    try:
        path.relative_to(root.resolve())
    except ValueError:
        return None
    if path.name not in _ALLOWED_DOC_NAMES:
        return None
    rel = path.relative_to(root).as_posix()
    return rel, path


def _module_canonical_paths(module: str) -> frozenset[str]:
    """该模块被 wiki 薄入口声明为 canonical 的 docs 相对路径集合。"""
    if not module:
        return frozenset()
    prefix = f"{module}:"
    try:
        from core.modules.ntq_knowledge import NtqKnowledge

        return frozenset(
            str(pointer).split(":", 1)[1]
            for entry in NtqKnowledge.wiki_catalog()
            for pointer in entry.get("canonical_docs") or []
            if str(pointer).startswith(prefix)
        )
    except Exception:
        return frozenset()

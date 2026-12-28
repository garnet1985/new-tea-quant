"""语料根路径（与检索实现同模块，不分家）。"""

from __future__ import annotations

from pathlib import Path

# …/ntq_knowledge/core/paths.py → parents[1] = ntq_knowledge
_MODULE_ROOT = Path(__file__).resolve().parents[1]
_WIKI_ROOT = _MODULE_ROOT / "wiki"


def module_root() -> Path:
    return _MODULE_ROOT


def wiki_root() -> Path:
    return _WIKI_ROOT


def framework_index_path() -> Path:
    return _WIKI_ROOT / "framework_index.md"

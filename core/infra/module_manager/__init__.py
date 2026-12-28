"""模块发现与清单。"""

from .module_manager import ModuleManager
from .contracts import ContentRoot
from .core.typed_registry import parse_typed_name, typed_module_name
from .constants import (
    CONTENT_KIND_DATA_CONTRACT,
    CONTENT_KIND_DATA_SOURCE,
    CONTENT_KIND_POST_PROCESS_ADAPTERS,
    CONTENT_KIND_POST_PROCESS_PROCESSORS,
    CONTENT_KIND_SERIES_RELATION,
    CONTENT_KIND_TABLES,
    CONTENT_KIND_TAGS,
    CONTENT_KINDS,
)

__all__ = [
    "ModuleManager",
    "ContentRoot",
    "parse_typed_name",
    "typed_module_name",
    "CONTENT_KIND_TABLES",
    "CONTENT_KIND_DATA_CONTRACT",
    "CONTENT_KIND_DATA_SOURCE",
    "CONTENT_KIND_POST_PROCESS_ADAPTERS",
    "CONTENT_KIND_POST_PROCESS_PROCESSORS",
    "CONTENT_KIND_SERIES_RELATION",
    "CONTENT_KIND_TAGS",
    "CONTENT_KINDS",
]

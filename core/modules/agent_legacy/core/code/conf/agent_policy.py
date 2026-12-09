"""模型请求写入/只读路径的硬准则。提示词里的约定不能代替这里的检查。"""

from __future__ import annotations

from pathlib import Path

from core.infra.module_manager import (
    CONTENT_KIND_DATA_CONTRACT,
    CONTENT_KIND_DATA_SOURCE,
    CONTENT_KIND_POST_PROCESS_ADAPTERS,
    CONTENT_KIND_POST_PROCESS_PROCESSORS,
    CONTENT_KIND_SERIES_RELATION,
    CONTENT_KIND_TABLES,
    ModuleManager,
)
from core.infra.project_context import ProjectContext
from core.modules.agent_legacy.contracts import AgentError
from core.modules.agent_legacy.core.code.conf.conf import WRITE_PATH_LIMIT

_SECRET_NAMES = frozenset(
    {
        "api_key.txt",
        "credentials.json",
        "membership.json",
        ".env",
    }
)

# data_ext 可写的模块内相对段（相对 modules/<id>/）
_MODULE_WRITE_REL = (
    Path("tables"),
    Path("data_contract"),
    Path("data_source"),
    Path("series_relation"),
    Path("post_process") / "adapters",
    Path("post_process") / "post_processors",
)


def resolve_user_write_path(relative: str) -> Path:
    """把相对路径解析到允许的 userspace 子目录。

    允许：
    - ``strategies/``、``tags/``（运算资产）
    - ``modules/<custom_id>/{tables,data_contract,data_source,post_process/...}/``（data_ext）

    拒绝：绝对路径、``..``、以及 userspace 里的配置、密钥和会员凭证。
    """
    parts = _normalize_relative(relative, label="写入")
    userspace = ProjectContext.path.get_userspace_root().resolve()
    candidate = (userspace.joinpath(*parts)).resolve()
    roots = _write_roots()
    allowed = any(
        candidate != root and candidate.is_relative_to(root) for root in roots
    )
    if not allowed:
        raise AgentError(
            f"写入路径不在允许范围内：{relative}。"
            "只允许 strategies/、tags/、"
            "以及 modules/<启用的 custom 模块>/"
            "{tables,data_contract,data_source,post_process/...} 下的相对路径"
        )
    return candidate


def resolve_user_read_path(relative: str) -> Path:
    """把相对路径解析到允许只读的 userspace 子树。

    允许 ``strategies/``、``tags/``、``modules/``、以及 ``system/agent/``
    （本机 Agent 覆盖）。其它 ``system/``（含 llm 密钥）拒绝。无无扁平 extensions。
    """
    parts = _normalize_relative(relative, label="读取")
    if parts[0] == "system" and (len(parts) < 2 or parts[1] != "agent"):
        raise AgentError(f"读取路径不在允许范围内：{relative}")
    if parts[-1] in _SECRET_NAMES:
        raise AgentError(f"拒绝读取敏感文件：{relative}")

    userspace = ProjectContext.path.get_userspace_root().resolve()
    candidate = (userspace.joinpath(*parts)).resolve()
    if not candidate.is_relative_to(userspace):
        raise AgentError(f"读取路径不在允许范围内：{relative}")
    roots = _read_roots()
    allowed = any(
        candidate == root or candidate.is_relative_to(root) for root in roots
    )
    if not allowed:
        raise AgentError(
            f"读取路径不在允许范围内：{relative}。"
            "只允许 strategies/、tags/、modules/、system/agent/ 下的相对路径"
        )
    try:
        rel = candidate.relative_to(userspace).parts
    except ValueError as exc:
        raise AgentError(f"读取路径不在允许范围内：{relative}") from exc
    if "llm_providers" in rel:
        raise AgentError(f"读取路径不在允许范围内：{relative}")
    if rel and rel[0] == "system" and (len(rel) < 2 or rel[1] != "agent"):
        raise AgentError(f"读取路径不在允许范围内：{relative}")
    if candidate.name in _SECRET_NAMES:
        raise AgentError(f"拒绝读取敏感文件：{relative}")
    return candidate


def _normalize_relative(relative: str, *, label: str) -> list[str]:
    raw = str(relative or "").strip().replace("\\", "/")
    if not raw or len(raw) > WRITE_PATH_LIMIT or "\x00" in raw:
        raise AgentError(f"{label}路径不在允许范围内")
    if raw.startswith("/") or Path(raw).is_absolute():
        raise AgentError(f"{label}路径不在允许范围内：{raw}")
    parts = [part for part in raw.split("/") if part not in ("", ".")]
    if not parts or any(part == ".." for part in parts):
        raise AgentError(f"{label}路径不在允许范围内：{raw}")
    return parts


def _active_custom_module_write_roots() -> list[Path]:
    roots: list[Path] = []
    for rec in ModuleManager.list_active_code_modules():
        if rec.package != "custom" or rec.typed_kind:
            continue
        for rel in _MODULE_WRITE_REL:
            roots.append((rec.root / rel).resolve())
    return roots


def _write_roots() -> tuple[Path, ...]:
    path = ProjectContext.path
    return (
        path.get_strategies_root().resolve(),
        path.get_tags_root().resolve(),
        *_active_custom_module_write_roots(),
    )


def _read_roots() -> tuple[Path, ...]:
    path = ProjectContext.path
    return (
        path.get_strategies_root().resolve(),
        path.get_tags_root().resolve(),
        (path.get_userspace_root() / "modules").resolve(),
        path.get_agent_extensions_directory().resolve(),
    )


# 供测试 / 文档引用的 kind 常量（与 ModuleManager 对齐）
CONTENT_WRITE_KINDS = (
    CONTENT_KIND_TABLES,
    CONTENT_KIND_DATA_CONTRACT,
    CONTENT_KIND_DATA_SOURCE,
    CONTENT_KIND_SERIES_RELATION,
    CONTENT_KIND_POST_PROCESS_ADAPTERS,
    CONTENT_KIND_POST_PROCESS_PROCESSORS,
)

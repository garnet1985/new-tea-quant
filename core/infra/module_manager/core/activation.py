"""启动/任务前装配：按拓扑加载启用的 custom 包并调用 ``activate()``。"""

from __future__ import annotations

import importlib
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Set

from core.infra.module_manager.contracts import ModuleRecord
from core.infra.project_context import ProjectContext

logger = logging.getLogger(__name__)

_activated: Set[str] = set()


@dataclass(frozen=True)
class ActivationResult:
    """单模块装配结果。"""

    name: str
    import_name: Optional[str]
    ok: bool
    detail: Optional[str] = None


def reset_activation_state_for_tests() -> None:
    """测试用：清空已装配集合。"""
    _activated.clear()


def custom_import_name(root: Path) -> Optional[str]:
    """``userspace/modules/foo[/bar]`` → ``userspace.modules.foo[.bar]``。"""
    modules_root = ProjectContext.path.get_userspace_root() / "modules"
    try:
        rel = root.resolve().relative_to(modules_root.resolve())
    except ValueError:
        return None
    parts = [p for p in rel.parts if p and p != "."]
    if not parts:
        return None
    return "userspace.modules." + ".".join(parts)


def activate_custom_modules(records: List[ModuleRecord]) -> List[ActivationResult]:
    """按传入顺序装配 ``package=custom`` 且健康启用的代码模块。

    - 推导 ``userspace.modules…`` 并 ``importlib.import_module``
    - 若包根导出可调用 ``activate``，则调用（无则仅 import）
    - 失败记入结果并打日志，**不抛**、不阻断后续模块
    - 同名本进程只装配一次（不做热卸载）
    """
    results: List[ActivationResult] = []
    for rec in records:
        if rec.package != "custom" or rec.typed_kind:
            continue
        if not rec.enabled or rec.health != "ok":
            continue
        if rec.name in _activated:
            results.append(
                ActivationResult(
                    name=rec.name,
                    import_name=None,
                    ok=True,
                    detail="already_activated",
                )
            )
            continue
        import_name = custom_import_name(rec.root)
        if not import_name:
            results.append(
                ActivationResult(
                    name=rec.name,
                    import_name=None,
                    ok=False,
                    detail="import_path_unresolved",
                )
            )
            logger.warning(
                "module activate skip %s: cannot map root %s to userspace.modules",
                rec.name,
                rec.root,
            )
            continue
        try:
            mod = importlib.import_module(import_name)
            activate_fn = getattr(mod, "activate", None)
            if callable(activate_fn):
                activate_fn()
            _activated.add(rec.name)
            results.append(
                ActivationResult(name=rec.name, import_name=import_name, ok=True)
            )
        except Exception as exc:
            detail = f"{type(exc).__name__}:{exc}"
            results.append(
                ActivationResult(
                    name=rec.name,
                    import_name=import_name,
                    ok=False,
                    detail=detail,
                )
            )
            logger.exception("module activate failed: %s (%s)", rec.name, import_name)
    return results


__all__ = [
    "ActivationResult",
    "activate_custom_modules",
    "custom_import_name",
    "reset_activation_state_for_tests",
]

"""模块 conf：defaults.yaml ⊕ userspace/system/config/modules/<name>.yaml。"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import yaml

from core.infra.project_context import ProjectContext

# module_name -> (ui_exposed keys, coerce map, cache_clear)
_ConfHooks = Tuple[frozenset, Dict[str, Callable[[Any], Any]], Optional[Callable[[], None]]]


def _ai_hooks() -> _ConfHooks:
    from core.infra.ai.conf import clear_cache, coerce_ui_value, ui_exposed_keys

    return (ui_exposed_keys(), coerce_ui_value, clear_cache)


# 仅登记会进设置页 conf_bind 的模块；内部 tunables 不走 UI conf API。
_HOOKS: Dict[str, Callable[[], _ConfHooks]] = {
    "infra.ai": _ai_hooks,
}


def find_module_dir(module_name: str) -> Optional[Path]:
    from core.infra.module_manager import ModuleManager

    return ModuleManager.find_dir(module_name)


def userspace_conf_path(module_name: str) -> Path:
    return ProjectContext.path.get_user_config_root() / "modules" / f"{module_name}.yaml"


def _read_yaml(path: Path) -> Dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise ValueError(f"conf_unreadable:{path}") from exc
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError("conf_not_mapping")
    return data


def load_defaults(module_name: str) -> Dict[str, Any]:
    mod_dir = find_module_dir(module_name)
    if mod_dir is None:
        raise ValueError("module_not_found")
    return _read_yaml(mod_dir / "conf" / "defaults.yaml")


def load_override(module_name: str) -> Dict[str, Any]:
    return _read_yaml(userspace_conf_path(module_name))


def merged_conf(module_name: str) -> Dict[str, Any]:
    base = load_defaults(module_name)
    overlay = load_override(module_name)
    out = dict(base)
    out.update(overlay)
    return out


def _hooks_for(module_name: str) -> Optional[_ConfHooks]:
    factory = _HOOKS.get(module_name)
    if not factory:
        return None
    return factory()


def ui_conf_view(module_name: str) -> Dict[str, Any]:
    """仅 UI 可暴露键的合并视图。"""
    hooks = _hooks_for(module_name)
    merged = merged_conf(module_name)
    if hooks is None:
        return {}
    exposed, _, _ = hooks
    return {k: merged[k] for k in exposed if k in merged}


def put_ui_conf(module_name: str, values: Dict[str, Any]) -> Dict[str, Any]:
    """写入 userspace override（仅暴露键）；返回合并后的 UI 视图。"""
    if not isinstance(values, dict):
        raise ValueError("values_not_object")
    hooks = _hooks_for(module_name)
    if hooks is None:
        raise ValueError("conf_not_exposed")
    exposed, coerce_fn, clear_fn = hooks
    # 确保模块存在
    load_defaults(module_name)

    cleaned: Dict[str, Any] = {}
    unknown: List[str] = []
    for key, raw in values.items():
        k = str(key)
        if k not in exposed:
            unknown.append(k)
            continue
        try:
            cleaned[k] = coerce_fn(k, raw)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"bad_value:{k}") from exc
    if unknown:
        raise ValueError("unknown_keys:" + ",".join(sorted(unknown)))

    path = userspace_conf_path(module_name)
    existing = load_override(module_name)
    existing.update(cleaned)
    # 只保留仍属暴露集的键，避免脏文件膨胀
    existing = {k: v for k, v in existing.items() if k in exposed}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        yaml.safe_dump(existing, allow_unicode=True, sort_keys=True),
        encoding="utf-8",
    )
    if clear_fn:
        clear_fn()
    return ui_conf_view(module_name)

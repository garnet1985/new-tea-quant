"""依赖解析、图查询、启用前 unmet 检查、disable 连带闭包。"""

from __future__ import annotations

from collections import defaultdict, deque
from typing import Dict, List, Optional, Sequence, Set

from core.infra.module_manager.contracts import (
    DependencySpec,
    DisablePreview,
    ModuleRecord,
    UnmetDependency,
)


def parse_dependencies(raw: object) -> List[DependencySpec]:
    """解析 module_info.dependencies → DependencySpec 列表。非法条目跳过。"""
    if not isinstance(raw, list):
        return []
    out: List[DependencySpec] = []
    seen: set[str] = set()
    for item in raw:
        name = ""
        min_version: Optional[str] = None
        if isinstance(item, str):
            name = item.strip()
        elif isinstance(item, dict):
            name = str(item.get("name") or "").strip()
            mv = item.get("min_version")
            if mv is not None and str(mv).strip():
                min_version = str(mv).strip()
        if not name or name in seen:
            continue
        seen.add(name)
        out.append(DependencySpec(name=name, min_version=min_version))
    return out


def semver_ge(installed: str, required: str) -> bool:
    """已装版本 ≥ 要求；解析失败视为不满足。"""
    a, b = _semver_tuple(installed), _semver_tuple(required)
    if a is None or b is None:
        return False
    return a >= b


def _semver_tuple(version: str) -> Optional[tuple[int, ...]]:
    s = str(version or "").strip().lstrip("vV")
    if not s:
        return None
    parts: list[int] = []
    for seg in s.split(".")[:4]:
        n = ""
        for ch in seg:
            if ch.isdigit():
                n += ch
            else:
                break
        parts.append(int(n) if n else 0)
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts)


def index_by_name(records: Sequence[ModuleRecord]) -> Dict[str, ModuleRecord]:
    """按 name 索引；同名时优先 ``health=ok``（撞名败者不会盖掉胜者）。"""
    out: Dict[str, ModuleRecord] = {}
    for rec in records:
        if str(rec.name).startswith("_invalid:"):
            continue
        prev = out.get(rec.name)
        if prev is None:
            out[rec.name] = rec
        elif prev.health != "ok" and rec.health == "ok":
            out[rec.name] = rec
    return out


def dependencies_of(
    name: str,
    records: Sequence[ModuleRecord],
) -> List[DependencySpec]:
    rec = index_by_name(records).get(str(name or "").strip())
    if rec is None:
        return []
    return list(rec.dependencies)


def dependents_of(
    name: str,
    records: Sequence[ModuleRecord],
    *,
    enabled_only: bool = False,
) -> List[str]:
    """谁声明依赖 ``name``（直接下游）。"""
    key = str(name or "").strip()
    if not key:
        return []
    out: List[str] = []
    for rec in records:
        if str(rec.name).startswith("_invalid:"):
            continue
        if rec.health != "ok":
            continue
        if enabled_only and not rec.enabled:
            continue
        if any(d.name == key for d in rec.dependencies):
            out.append(rec.name)
    return sorted(out)


def unmet_dependencies(
    name: str,
    records: Sequence[ModuleRecord],
    *,
    core_version: Optional[str] = None,
) -> List[UnmetDependency]:
    """启用前检查：本模块 min_compatible_core + 每条依赖。"""
    by_name = index_by_name(records)
    rec = by_name.get(str(name or "").strip())
    if rec is None:
        return [UnmetDependency(name=str(name or ""), reason="missing")]

    unmet: List[UnmetDependency] = []

    if rec.min_compatible_core and core_version:
        if not semver_ge(core_version, rec.min_compatible_core):
            unmet.append(
                UnmetDependency(
                    name=rec.name,
                    reason="core_too_old",
                    detail=f"need>={rec.min_compatible_core}; have={core_version}",
                )
            )

    for dep in rec.dependencies:
        target = by_name.get(dep.name)
        if target is None:
            unmet.append(UnmetDependency(name=dep.name, reason="missing"))
            continue
        if rec.package == "core" and target.package == "custom":
            unmet.append(
                UnmetDependency(
                    name=dep.name,
                    reason="forbidden_edge",
                    detail="core must not depend on custom",
                )
            )
            continue
        if not target.enabled:
            unmet.append(UnmetDependency(name=dep.name, reason="disabled"))
            continue
        if target.health != "ok":
            unmet.append(
                UnmetDependency(
                    name=dep.name,
                    reason="unhealthy",
                    detail=target.health_detail or target.health,
                )
            )
            continue
        if target.package == "custom":
            if not dep.min_version:
                unmet.append(
                    UnmetDependency(
                        name=dep.name,
                        reason="version_too_low",
                        detail="custom dep requires min_version",
                    )
                )
            elif not semver_ge(target.version, dep.min_version):
                unmet.append(
                    UnmetDependency(
                        name=dep.name,
                        reason="version_too_low",
                        detail=f"need>={dep.min_version}; have={target.version}",
                    )
                )
    return unmet


def _reverse_adj(records: Sequence[ModuleRecord]) -> Dict[str, List[str]]:
    """dep_name → [modules that declare dependency on it]."""
    adj: Dict[str, List[str]] = defaultdict(list)
    for rec in records:
        if str(rec.name).startswith("_invalid:"):
            continue
        for dep in rec.dependencies:
            adj[dep.name].append(rec.name)
    return adj


def transitive_dependents(
    name: str,
    records: Sequence[ModuleRecord],
    *,
    enabled_only: bool = True,
    custom_only: bool = True,
) -> List[str]:
    """传递下游（不含 ``name``）。默认仅 enabled + custom（可关）。"""
    key = str(name or "").strip()
    if not key:
        return []
    by_name = index_by_name(records)
    adj = _reverse_adj(records)
    out: List[str] = []
    seen: Set[str] = {key}
    queue: deque[str] = deque([key])
    while queue:
        cur = queue.popleft()
        for child in adj.get(cur, []):
            if child in seen:
                continue
            rec = by_name.get(child)
            if rec is None:
                continue
            if enabled_only and not rec.enabled:
                continue
            if custom_only and not rec.can_disable:
                continue
            seen.add(child)
            out.append(child)
            queue.append(child)
    return sorted(out)


def _topo_enable_order(nodes: Set[str], by_name: Dict[str, ModuleRecord]) -> List[str]:
    """子图正向拓扑（依赖在前）。环则剩余按名追加。"""
    if not nodes:
        return []
    indeg: Dict[str, int] = {n: 0 for n in nodes}
    fwd: Dict[str, List[str]] = defaultdict(list)  # dep → depender
    for n in nodes:
        rec = by_name.get(n)
        if rec is None:
            continue
        for dep in rec.dependencies:
            if dep.name in nodes:
                fwd[dep.name].append(n)
                indeg[n] += 1
    queue = deque(sorted(n for n, d in indeg.items() if d == 0))
    order: List[str] = []
    while queue:
        cur = queue.popleft()
        order.append(cur)
        for nxt in sorted(fwd.get(cur, [])):
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                queue.append(nxt)
    if len(order) != len(nodes):
        order.extend(sorted(nodes - set(order)))
    return order


def activation_order(
    records: Sequence[ModuleRecord],
    *,
    enabled_only: bool = True,
    healthy_only: bool = True,
) -> List[str]:
    """装配序：启用（且可选健康）模块的正向拓扑（依赖在前）。"""
    by_name = index_by_name(records)
    nodes: Set[str] = set()
    for rec in by_name.values():
        if enabled_only and not rec.enabled:
            continue
        if healthy_only and rec.health != "ok":
            continue
        nodes.add(rec.name)
    return _topo_enable_order(nodes, by_name)


def disable_order(
    name: str,
    records: Sequence[ModuleRecord],
    *,
    enabled_only: bool = True,
) -> List[str]:
    """关闭顺序：子图逆拓扑（下游先，``name`` 最后）。无下游则 ``[name]``。"""
    key = str(name or "").strip()
    if not key:
        return []
    by_name = index_by_name(records)
    if key not in by_name:
        return []
    cascade = transitive_dependents(
        key, records, enabled_only=enabled_only, custom_only=True
    )
    nodes: Set[str] = {key, *cascade}
    enable_topo = _topo_enable_order(nodes, by_name)
    disable = list(reversed(enable_topo))
    if key in disable:
        disable = [n for n in disable if n != key] + [key]
    return disable


def preview_disable(
    name: str,
    records: Sequence[ModuleRecord],
    *,
    enabled_only: bool = True,
) -> Optional[DisablePreview]:
    key = str(name or "").strip()
    if not key or key not in index_by_name(records):
        return None
    order = disable_order(key, records, enabled_only=enabled_only)
    cascade = [n for n in order if n != key]
    return DisablePreview(module=key, will_disable=order, cascade=cascade)


__all__ = [
    "parse_dependencies",
    "semver_ge",
    "index_by_name",
    "dependencies_of",
    "dependents_of",
    "unmet_dependencies",
    "transitive_dependents",
    "activation_order",
    "disable_order",
    "preview_disable",
]

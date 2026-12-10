"""ChainToolPolicy 解析。见 DEC-10。"""

from __future__ import annotations

from typing import Dict, FrozenSet, Iterable, Set


def resolve_tools(
    policy: Dict[str, object],
    *,
    catalog: Iterable[str],
) -> FrozenSet[str]:
    """include 优先于 all；再扣 exclude；未声明 → 空集。"""
    names = set(catalog)
    include = policy.get("include")
    use_all = bool(policy.get("all"))
    exclude = policy.get("exclude") or []
    if include is not None:
        base: Set[str] = set(include) & names  # type: ignore[arg-type]
    elif use_all:
        base = set(names)
    else:
        base = set()
    for name in exclude:  # type: ignore[union-attr]
        base.discard(str(name))
    return frozenset(base)

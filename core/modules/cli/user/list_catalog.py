"""跨模块 ``cli.py list <resource>`` catalog。

resource 带域前缀（如 ``stock.area``），避免全局撞名。
各域查询走对应模块公开 API；本文件只做编排与展示。
"""

from __future__ import annotations

import json
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

# stock.* → DataManager.stock.list.load_filter_options 的维度名
_STOCK_FILTER_RESOURCES: Dict[str, str] = {
    "stock.area": "area",
    "stock.industry": "industry",
    "stock.board": "board",
    "stock.market": "market",
    "stock.list_status": "list_status",
}

_STOCK_GROUP = "stock"

# 集合用复数；单数是兼容别名（见 _STATIC_ALIASES）
_STATIC_LOADERS: Dict[str, Callable[[], List[Dict[str, Any]]]] = {}
_STATIC_ALIASES: Dict[str, str] = {
    "datakey": "datakeys",
    "tag": "tags",
    "strategy": "strategies",
    "indicator": "indicators",
    "table": "tables",
    "markets": "market_rules",
    "market_rule": "market_rules",
}


def _register_static() -> None:
    if _STATIC_LOADERS:
        return
    _STATIC_LOADERS.update(
        {
            "datakeys": _load_datakeys,
            "tags": _load_tags,
            "strategies": _load_strategies,
            "indicators": _load_indicators,
            "tables": _load_tables,
            "market_rules": _load_market_rules,
        }
    )


def _resolve_static(key: str) -> Optional[str]:
    """返回规范复数名；未知则 None。"""
    _register_static()
    if key in _STATIC_LOADERS:
        return key
    alias = _STATIC_ALIASES.get(key)
    if alias and alias in _STATIC_LOADERS:
        return alias
    return None


def known_resources() -> List[str]:
    """已注册 resource（含单数别名；不含动态 ``tag.<id>``）。"""
    _register_static()
    return sorted(
        set(_STOCK_FILTER_RESOURCES)
        | set(_STATIC_LOADERS)
        | set(_STATIC_ALIASES)
        | {_STOCK_GROUP}
    )


def resource_help_lines() -> List[str]:
    _register_static()
    lines = [
        "用法: python cli.py list <resource>",
        "      python cli.py ls <resource>",
        "",
        "股票池维度（settings.data.stock_list_filter）:",
    ]
    for name in sorted(_STOCK_FILTER_RESOURCES):
        dim = _STOCK_FILTER_RESOURCES[name]
        lines.append(f"  {name:<22} → filter 键 {dim}")
    lines.extend(
        [
            "  stock                  → 一次列出全部股票池维度",
            "",
            "其它（集合用复数；单数别名仍可用）:",
            "  datakeys               → data_key（type / scope）",
            "  tags                   → 已发现的 tag 场景",
            "  tag.<key>              → 某 tag 的 tag_definitions（推荐 meta.key；也可用路径 id）",
            "  strategies             → 已发现策略（key / is_enabled / name / id）",
            "  indicators             → 可用技术指标名",
            "  tables                 → 已注册逻辑表名",
            "  market_rules           → 市场交易规则（market_id / name / source / mounted）",
            "",
            "例: python cli.py list datakeys --json",
            "    python cli.py list tags",
            "    python cli.py list tag.market_cap_tier",
            "    python cli.py list strategies",
            "    python cli.py ls market_rules",
        ]
    )
    return lines


def run(resource: Optional[str], *, as_json: bool = False) -> int:
    """执行 list；成功 0，未知 resource 1。"""
    _register_static()
    key = str(resource or "").strip()
    if not key:
        for line in resource_help_lines():
            print(line, flush=True)
        return 0

    if key == _STOCK_GROUP:
        payload = _load_stock_options(dim=None)
        _print_grouped(payload, as_json=as_json, title="stock.*")
        return 0

    if key in _STOCK_FILTER_RESOURCES:
        dim = _STOCK_FILTER_RESOURCES[key]
        payload = _load_stock_options(dim=dim)
        _print_grouped(payload, as_json=as_json, title=key)
        return 0

    canonical = _resolve_static(key)
    if canonical is not None:
        items = _STATIC_LOADERS[canonical]()
        _print_items(canonical, items, as_json=as_json)
        return 0

    if key.startswith("tag.") and len(key) > 4:
        tag_id = key[4:]
        items, err = _load_tag_definitions(tag_id)
        if err:
            print(err, flush=True)
            return 1
        _print_items(key, items, as_json=as_json)
        return 0

    print(f"未知 resource: {key}", flush=True)
    print(flush=True)
    for line in resource_help_lines():
        print(line, flush=True)
    return 1


def _load_stock_options(dim: Optional[str]) -> Dict[str, List[Dict[str, Any]]]:
    from core.modules.data_manager import DataManager

    return DataManager().stock.list.load_filter_options(dim)


def _load_datakeys() -> List[Dict[str, Any]]:
    from core.modules.data_contract import ContractIssuer

    return ContractIssuer.list_catalog_entries()


def _load_market_rules() -> List[Dict[str, Any]]:
    from core.modules.market_rules import MarketRules

    return MarketRules.list_catalog_entries()


def _load_tags() -> List[Dict[str, Any]]:
    from core.modules.tag import Tag

    rows: List[Dict[str, Any]] = []
    for info in Tag.list_tag_infos(enabled_only=False):
        sid = str(
            info.get("unique_relative_path") or info.get("relative_path") or ""
        ).strip()
        rows.append(
            {
                "key": str(info.get("key") or "").strip(),
                "is_enabled": bool(info.get("is_enabled", False)),
                "name": str(info.get("display_name") or "").strip(),
                "id": sid,
            }
        )
    rows.sort(key=lambda r: (r.get("key") or "", r.get("id") or ""))
    return rows


def _load_strategies() -> List[Dict[str, Any]]:
    from core.modules.strategy import Strategy

    rows: List[Dict[str, Any]] = []
    for info in Strategy.list_strategy_infos(enabled_only=False):
        sid = str(
            info.get("unique_relative_path") or info.get("relative_path") or ""
        ).strip()
        rows.append(
            {
                "key": str(info.get("key") or "").strip(),
                "is_enabled": bool(info.get("is_enabled", False)),
                "name": str(info.get("display_name") or "").strip(),
                "id": sid,
            }
        )
    rows.sort(key=lambda r: (r.get("key") or "", r.get("id") or ""))
    return rows


def _load_tag_definitions(tag_ref: str) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """``tag_ref`` 为 meta.key（推荐）或路径 id。"""
    from core.modules.tag import Tag

    return Tag.list_definitions(tag_ref)


def _load_indicators() -> List[Dict[str, Any]]:
    from core.modules.indicator import Indicator

    return [{"value": name, "name": name} for name in Indicator.list_indicators()]


def _load_tables() -> List[Dict[str, Any]]:
    from core.modules.data_manager import DataManager

    return [{"value": name, "name": name} for name in DataManager().list_tables()]


def _print_grouped(
    payload: Dict[str, List[Dict[str, Any]]],
    *,
    as_json: bool,
    title: str,
) -> None:
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2), flush=True)
        return
    if not payload:
        print(f"{title}: （无选项）", flush=True)
        return
    for dim, rows in payload.items():
        print(f"[{dim}] {len(rows)} 项", flush=True)
        for row in rows:
            print(f"  {_format_item(row)}", flush=True)
        print(flush=True)


def _print_items(
    resource: str,
    items: Sequence[Dict[str, Any]],
    *,
    as_json: bool,
) -> None:
    if as_json:
        print(
            json.dumps({resource: list(items)}, ensure_ascii=False, indent=2),
            flush=True,
        )
        return
    print(f"[{resource}] {len(items)} 项", flush=True)
    if not items:
        print("  （无）", flush=True)
        return
    for row in items:
        print(f"  {_format_item(row)}", flush=True)


def _format_item(row: Dict[str, Any]) -> str:
    if "key" in row and ("type" in row or "scope" in row):
        key = str(row.get("key") or "")
        ctype = str(row.get("type") or "-")
        scope = str(row.get("scope") or "-")
        name = str(row.get("display_name") or "").strip()
        line = f"{key:<36} type={ctype:<16} scope={scope}"
        if name:
            line = f"{line}  {name}"
        return line

    # tag / strategy：key → is_enabled(bool) → name → id（id 最长放最后）
    if "is_enabled" in row and "id" in row and "key" in row:
        key = str(row.get("key") or "").strip() or "-"
        enabled = bool(row.get("is_enabled"))
        name = str(
            row.get("name") or row.get("display_name") or ""
        ).strip()
        sid = str(row.get("id") or "").strip() or "-"
        parts = [f"{key:<24}", f"is_enabled={enabled}"]
        if name:
            parts.append(name)
        parts.append(f"id={sid}")
        return " ".join(parts)

    if "market_id" in row:
        mid = str(row.get("market_id") or row.get("key") or "").strip() or "-"
        name = str(row.get("name") or "").strip()
        source = str(row.get("source") or "").strip()
        mounted = bool(row.get("mounted"))
        parts = [f"{mid:<24}"]
        if name:
            parts.append(name)
        if source:
            parts.append(f"source={source}")
        parts.append(f"mounted={mounted}")
        return " ".join(parts)

    value = str(
        row.get("value") or row.get("name") or row.get("key") or ""
    ).strip()
    label = str(
        row.get("label") or row.get("display_name") or ""
    ).strip()
    code = str(row.get("code") or "").strip()
    desc = str(row.get("description") or "").strip()
    parts = [value] if value else []
    if label and label != value:
        parts.append(f"({label})")
    if code and code != value:
        parts.append(f"code={code}")
    if desc:
        parts.append(f"— {desc}")
    return " ".join(parts) if parts else str(row)


__all__ = ["known_resources", "resource_help_lines", "run"]

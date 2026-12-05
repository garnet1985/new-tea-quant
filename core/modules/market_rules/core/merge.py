#!/usr/bin/env python3
"""Userspace 与 core 市场规则 JSON 合并。"""

from __future__ import annotations

import copy
from typing import Any, Dict, List


def merge_market_rules_dicts(core: Dict[str, Any], user: Dict[str, Any]) -> Dict[str, Any]:
    """深合并市场规则配置；list 若元素带 id/key 则按标识合并，否则用户整表覆盖。"""
    if not user:
        return copy.deepcopy(core)
    if not core:
        return copy.deepcopy(user)
    return _merge_dict(copy.deepcopy(core), user)


def _merge_dict(base: Dict[str, Any], overlay: Dict[str, Any]) -> Dict[str, Any]:
    for key, user_val in overlay.items():
        if key not in base:
            base[key] = copy.deepcopy(user_val)
            continue
        base_val = base[key]
        if isinstance(user_val, dict) and isinstance(base_val, dict):
            base[key] = _merge_dict(base_val, user_val)
        elif isinstance(user_val, list) and isinstance(base_val, list):
            base[key] = _merge_list(base_val, user_val)
        else:
            base[key] = copy.deepcopy(user_val)
    return base


def _entry_id(item: Any) -> str:
    """列表项身份：risk_tags 用 ``id``；fee_components / amplitude|lot rules 用 ``key``（异质 SSOT，非旧字段兼容）。"""
    if not isinstance(item, dict):
        return ""
    for k in ("id", "key"):
        raw = item.get(k)
        if raw is not None and str(raw).strip():
            return str(raw).strip()
    return ""


def _merge_list(base: List[Any], overlay: List[Any]) -> List[Any]:
    if not overlay:
        return copy.deepcopy(base)
    if not all(isinstance(x, dict) and _entry_id(x) for x in overlay):
        return copy.deepcopy(overlay)
    if not all(isinstance(x, dict) and _entry_id(x) for x in base):
        return copy.deepcopy(overlay)

    out = copy.deepcopy(base)
    index = {_entry_id(x): i for i, x in enumerate(out)}
    for item in overlay:
        eid = _entry_id(item)
        if eid in index:
            i = index[eid]
            if isinstance(out[i], dict) and isinstance(item, dict):
                out[i] = _merge_dict(copy.deepcopy(out[i]), item)
            else:
                out[i] = copy.deepcopy(item)
        else:
            index[eid] = len(out)
            out.append(copy.deepcopy(item))
    return out


__all__ = ["merge_market_rules_dicts"]

"""本轮 FS 只读缓存：同一 path 已成功读过则 already_done，逼模型换路。"""

from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

_CacheKey = Tuple[str, str]
_CACHE: Dict[_CacheKey, Dict[str, Any]] = {}


def clear_fs_read_cache() -> None:
    _CACHE.clear()


def normalize_userspace_rel(path: str, *, default: str = "") -> str:
    text = str(path or "").strip().strip("/")
    if not text:
        return str(default or "").strip().strip("/")
    return text


def cache_get(kind: str, key: str) -> Optional[Dict[str, Any]]:
    hit = _CACHE.get((str(kind), str(key)))
    if hit is None:
        return None
    out = dict(hit)
    out["already_done"] = True
    if kind == "list_dir":
        out["note"] = (
            "本轮已列出过该目录（内容同上）。禁止再 list_dir；"
            "改用 search_files / read_file 或直接 reply。"
        )
    elif kind == "read_file":
        out["note"] = (
            "本轮已读过该文件片段（内容同上）。禁止无偏移地重复 read_file；"
            "要改内容用对应 write_*，或换 search_files / reply。"
        )
    else:
        out["note"] = "本轮已调用过，结果同上；请换路线，不要重复无意义调用。"
    return out


def cache_put(kind: str, key: str, result: Dict[str, Any]) -> None:
    if not isinstance(result, dict) or not result.get("ok"):
        return
    # 不缓存 already_done 回放本身
    stored = {k: v for k, v in result.items() if k != "already_done"}
    _CACHE[(str(kind), str(key))] = stored

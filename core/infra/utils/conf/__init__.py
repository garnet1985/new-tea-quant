"""Module default configuration (SSOT: defaults.yaml).

``pkg_index_defaults`` 必须在无 PyYAML 时仍可用：Dockerfile / install 引导层
会先 ``import Utils`` 再 ``pip install -r requirements.txt``（含 pyyaml）。
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any, Dict

_DEFAULTS_PATH = Path(__file__).resolve().parent / "defaults.yaml"

# 与 defaults.yaml ``pkg_index`` 对齐；无 yaml 时作引导回退。
_PKG_INDEX_FALLBACK: Dict[str, Any] = {
    "pip_timeout_sec": 15,
    "pip_retries": 1,
    "pypi_probe_sec": 2.0,
    "npm_fetch_timeout_ms": 15000,
    "npm_fetch_retries": 1,
}


@lru_cache(maxsize=1)
def defaults() -> Dict[str, Any]:
    try:
        import yaml
    except ModuleNotFoundError:
        return {"pkg_index": dict(_PKG_INDEX_FALLBACK)}

    with _DEFAULTS_PATH.open(encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if not isinstance(data, dict):
        return {"pkg_index": dict(_PKG_INDEX_FALLBACK)}
    return data


def pkg_index_defaults() -> Dict[str, Any]:
    block = defaults().get("pkg_index")
    if isinstance(block, dict) and block:
        return block
    return dict(_PKG_INDEX_FALLBACK)

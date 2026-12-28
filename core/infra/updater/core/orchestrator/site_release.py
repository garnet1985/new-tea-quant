"""官网发版探测契约（orchestrator 内自洽；不 import ntq_external）。

探测响应 JSON（约定）::

    {
      "version": "0.6.2",
      "min_upgrade_from": "0.6.2",
      "zip_url": "https://www.new-tea.cn/.../ntq-0.6.2.zip",
      "sha256": "可选"
    }

也接受 ``zip`` 作为 ``zip_url`` 别名。
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional

import helper

from core.infra.updater.constants import DEFAULT_SITE_BASE_URL, RELEASE_LATEST_PATH


class ReleaseProbeError(RuntimeError):
    """官网探测失败或响应不合约定。"""


class MinUpgradeFromError(RuntimeError):
    """本地版本低于远端要求的 min_upgrade_from。"""


@dataclass(frozen=True)
class ReleaseProbe:
    version: str
    min_upgrade_from: str
    zip_url: str
    sha256: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        out: Dict[str, Any] = {
            "version": self.version,
            "min_upgrade_from": self.min_upgrade_from,
            "zip_url": self.zip_url,
        }
        if self.sha256:
            out["sha256"] = self.sha256
        return out


def site_base_url(repo_root: Optional[Path] = None) -> str:
    """官网根：``NTQ_SITE_BASE_URL`` > membership.json base_url > 默认。"""
    env = (os.environ.get("NTQ_SITE_BASE_URL") or "").strip().rstrip("/")
    if env:
        return env
    configured = _membership_base_url(repo_root)
    if configured:
        return configured
    return DEFAULT_SITE_BASE_URL


def release_latest_url(repo_root: Optional[Path] = None) -> str:
    override = (os.environ.get("NTQ_RELEASE_LATEST_URL") or "").strip()
    if override:
        return override
    return f"{site_base_url(repo_root)}{RELEASE_LATEST_PATH}"


def parse_release_probe(payload: Dict[str, Any]) -> ReleaseProbe:
    if not isinstance(payload, dict):
        raise ReleaseProbeError("官网探测响应不是 JSON 对象")
    version = _req_str(payload, "version")
    min_from = _req_str(payload, "min_upgrade_from")
    zip_url = _req_str(payload, "zip_url", alt_keys=("zip",))
    sha_raw = payload.get("sha256")
    sha256 = str(sha_raw).strip() if isinstance(sha_raw, str) and sha_raw.strip() else None
    return ReleaseProbe(
        version=version,
        min_upgrade_from=min_from,
        zip_url=zip_url,
        sha256=sha256,
    )


def fetch_release_probe(repo_root: Optional[Path] = None) -> ReleaseProbe:
    """
    GET 官网 latest。开发绕过：``NTQ_UPDATE_FORCE_PROBE_JSON`` 指向本地 JSON 文件。
    """
    fixture = (os.environ.get("NTQ_UPDATE_FORCE_PROBE_JSON") or "").strip()
    if fixture:
        path = Path(fixture).expanduser().resolve()
        raw = helper.read_json_dict(path)
        if raw is None:
            raise ReleaseProbeError(f"NTQ_UPDATE_FORCE_PROBE_JSON 无效: {path}")
        return parse_release_probe(raw)

    url = release_latest_url(repo_root)
    data = helper.http_get_json(url, helper.REQUEST_TIMEOUT_SEC)
    if data is None:
        raise ReleaseProbeError(f"无法从官网获取发版信息: {url}")
    return parse_release_probe(data)


def assert_local_meets_min_upgrade_from(local_version: str, min_upgrade_from: str) -> None:
    """本地须 ``>= min_upgrade_from``，否则不可自动升到该包。"""
    if helper.semver_ge(local_version, min_upgrade_from):
        return
    raise MinUpgradeFromError(
        f"当前版本 {local_version} 低于本包要求的最低可升级版本 "
        f"{min_upgrade_from}；请先升级到中间版本或重装。"
    )


def _req_str(payload: Dict[str, Any], key: str, *, alt_keys: tuple[str, ...] = ()) -> str:
    for k in (key, *alt_keys):
        v = payload.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip()
    raise ReleaseProbeError(f"官网探测响应缺少字段: {key}")


def _membership_base_url(repo_root: Optional[Path]) -> str:
    try:
        if repo_root is not None:
            path = (
                repo_root
                / "userspace"
                / "system"
                / "config"
                / "membership"
                / "membership.json"
            )
            if path.is_file():
                data = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    raw = str(data.get("base_url") or "").strip().rstrip("/")
                    if raw:
                        return raw
        from core.infra.project_context import ProjectContext

        cfg = ProjectContext.path.get_membership_config_path()
        if cfg.is_file():
            data = json.loads(cfg.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                raw = str(data.get("base_url") or "").strip().rstrip("/")
                if raw:
                    return raw
    except Exception:
        pass
    return ""

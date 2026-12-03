"""Job pipeline runtime defaults（SSOT: conf/defaults.yaml ⊕ userspace）。"""

from __future__ import annotations

from core.infra.job_pipeline.conf import defaults as load_conf_defaults


def file_lock_timeout_sec() -> float:
    return float(load_conf_defaults()["file_lock_timeout_sec"])


def max_pending() -> int:
    return int(load_conf_defaults()["max_pending"])


def stale_after_progress_sec() -> int:
    return int(load_conf_defaults()["stale_after_progress_sec"])


def stale_after_no_progress_sec() -> int:
    return int(load_conf_defaults()["stale_after_no_progress_sec"])


# 兼容旧名：模块属性每次经 __getattr__ 读最新 conf
def __getattr__(name: str):
    if name == "FILE_LOCK_TIMEOUT_SEC":
        return file_lock_timeout_sec()
    if name == "DEFAULT_MAX_PENDING":
        return max_pending()
    if name == "STALE_AFTER_PROGRESS_SEC":
        return stale_after_progress_sec()
    if name == "STALE_AFTER_NO_PROGRESS_SEC":
        return stale_after_no_progress_sec()
    raise AttributeError(name)


__all__ = [
    "DEFAULT_MAX_PENDING",
    "FILE_LOCK_TIMEOUT_SEC",
    "STALE_AFTER_NO_PROGRESS_SEC",
    "STALE_AFTER_PROGRESS_SEC",
    "file_lock_timeout_sec",
    "max_pending",
    "stale_after_progress_sec",
    "stale_after_no_progress_sec",
]

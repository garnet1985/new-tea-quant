"""本机调试 Lab：默认关；开则把 Agent.run 电表写入 JSONL。"""

from __future__ import annotations

from core.modules.agent_legacy.core.code.lab.run_log import (
    compare_runs,
    lab_dir,
    lab_enabled,
    list_recent,
    maybe_append_lab_run,
    runs_path,
    tag_run,
)

__all__ = [
    "compare_runs",
    "lab_dir",
    "lab_enabled",
    "list_recent",
    "maybe_append_lab_run",
    "runs_path",
    "tag_run",
]

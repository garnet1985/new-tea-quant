"""userspace updater 运行时文件清单（handoff / sync_orchestrator 共用 SSOT）。"""

from __future__ import annotations

from typing import Sequence

# 拷到 ``userspace/system/updater/`` 的编排文件（不含 __test__）
ORCHESTRATOR_RUNTIME_FILES: Sequence[str] = (
    "pipeline.py",
    "helper.py",
    "run_apply.py",
    "upgrade_entry.py",
    "site_release.py",
    "handoff.py",
    "upgrade_plan.py",
    "runtime_manifest.py",
    "README.md",
)

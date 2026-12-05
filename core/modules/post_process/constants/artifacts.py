"""Post-processor 发现与扫描 UI 常量。"""

from __future__ import annotations

POST_PROCESSOR_DEF_FILENAMES: tuple[str, ...] = ("post_processor.json",)

SCAN_UI_ADAPTER = "presenter"
SCAN_UI_SLOT = "scan_report"
SCAN_UI_VIEW = "presenter"

RUN_PREFS_FILENAME = "post_process_run.json"
RUN_PREFS_ENABLE_KEY = "enable_post_process"

__all__ = [
    "POST_PROCESSOR_DEF_FILENAMES",
    "RUN_PREFS_ENABLE_KEY",
    "RUN_PREFS_FILENAME",
    "SCAN_UI_ADAPTER",
    "SCAN_UI_SLOT",
    "SCAN_UI_VIEW",
]
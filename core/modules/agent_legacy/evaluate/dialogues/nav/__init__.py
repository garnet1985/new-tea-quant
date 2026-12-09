"""Nav 阶段对话用例。"""

from core.modules.agent_legacy.evaluate.dialogues.nav.cases import (
    NAV_PROBE_CASES,
    NavProbeCase,
    expected_queue,
)
from core.modules.agent_legacy.evaluate.dialogues.nav.live_default_2026_12_09 import (
    LIVE_DEFAULT_2026_12_09,
)

# 目录约定：CASES = 精选探针 + 本机真实会话补录
CASES = [*NAV_PROBE_CASES, *LIVE_DEFAULT_2026_12_09]
NAV_PROBE_CASES_ALL = CASES

__all__ = [
    "CASES",
    "LIVE_DEFAULT_2026_12_09",
    "NAV_PROBE_CASES",
    "NAV_PROBE_CASES_ALL",
    "NavProbeCase",
    "expected_queue",
]

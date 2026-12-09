"""主循环骨架：nav → intent → chain → output | nav。"""

from __future__ import annotations

from typing import Any, Dict, Optional

from core.modules.agent.core.code.infra.loop.types import StepResult


def run_until_output(
    *,
    user_text: str,
    session_id: str,
    provider_id: str,
    billing: Optional[Dict[str, Any]] = None,
) -> StepResult:
    """尚未接线；占位。"""
    raise NotImplementedError("loop.runner 待实现")

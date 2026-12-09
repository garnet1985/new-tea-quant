"""缺口表命中：说清还没接上，并给出表里的那句替代。"""

from __future__ import annotations

from core.modules.agent_legacy.core.code.executor.shared.track_prompt import track_local_prompt
from core.modules.agent_legacy.core.code.executor.unknown.run import run as run_unknown
from core.modules.agent_legacy.core.code.nav.gaps import match_gap


def run(text: str) -> str:
    hit = match_gap(text)
    if hit is None:
        return run_unknown(text)
    track_local_prompt(kind="gap", question=text, intent="gap")
    return hit.alt

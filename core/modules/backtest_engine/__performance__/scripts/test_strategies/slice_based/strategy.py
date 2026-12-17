"""BE performance baseline — slice_based（随机机会，对齐 userspace random_3pct）。

与 ``userspace/strategies/demo/random_3pct`` 同构：固定 seed/概率，可重复。
不覆盖 ``on_calendar_slice``；测 SliceOrchestrator 时勿改 hooks 语义。
"""
from __future__ import annotations

import zlib

from core.modules.strategy.contracts import Records, StrategyContext, StrategyHooks

_BUCKETS = 10_000


def draw_hit(entity_id: str, day: str, seed: int, probability: float) -> bool:
    """把概率落到固定桶上。0.03 即 10000 桶里命中前 300 桶。"""
    token = f"{int(seed)}\t{entity_id}\t{day}".encode()
    bucket = zlib.crc32(token) % _BUCKETS
    threshold = int(round(float(probability) * _BUCKETS))
    return 0 < threshold and bucket < threshold


class RandomEntryStrategy(StrategyHooks):
    """不看价格。当日该股按 core.probability 抽中才记为机会。"""

    def is_opportunity(self, ctx: StrategyContext, records: Records) -> bool:
        bar = records.latest
        if not isinstance(bar, dict):
            return False
        day = str(bar.get("date") or "").strip()
        entity_id = str(records.entity_id or "").strip()
        if not day or not entity_id:
            return False
        probability = float(ctx.core.get("probability", 0.03))
        seed = int(ctx.core.get("seed", 1))
        return draw_hit(entity_id, day, seed, probability)

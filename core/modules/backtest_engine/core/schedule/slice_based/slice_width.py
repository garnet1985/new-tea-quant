"""Slice memory / width / queue planning (SOT: docs/SLICE_BASED_ALGORITHM.md).

All algorithm entry points are classmethods on ``SliceMemoryPlanner``.
Peak resident slices = ``compute_slices + queue_depth + reader_workers``.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional


class SliceWidthError(ValueError):
    """Slice plan cannot be resolved without OOM / readiness risk."""


@dataclass(frozen=True)
class SliceMemoryPlan:
    """Resolved width + resident shape for slice_based."""

    slice_open_days: int
    queue_depth: int
    reader_workers: int
    compute_slices: int
    peak_slices: int
    mb_per_open_day: float
    min_required: int
    budget_mb: float


class SliceMemoryPlanner:
    """Plan formal slice width and queue under peak resident memory.

    ``peak_slices = compute_slices + queue_depth + reader_workers``.
    Memory-tight runs may shrink ``R`` then ``N`` down to ``0`` (peak=2).
    """

    SAFETY = 0.8
    PROBE_PLAN_SAFETY = 1.1
    COMPUTE_SLICES = 2
    DEFAULT_MIN_REQUIRED = 20
    COMPUTE_PROCESSES = 1

    @classmethod
    def default_min_required(cls, min_required: Optional[int]) -> int:
        raw = 0 if min_required is None else int(min_required)
        return cls.DEFAULT_MIN_REQUIRED if raw <= 0 else max(1, raw)

    @classmethod
    def reader_workers_from_cpu(cls, *, cpu_count: int, reserve_cores: int) -> int:
        """Readers = max(0, cores - reserved - 1 compute process)."""
        return max(0, int(cpu_count) - max(0, int(reserve_cores)) - cls.COMPUTE_PROCESSES)

    @classmethod
    def peak_slices(cls, *, queue_depth: int, reader_workers: int) -> int:
        return cls.COMPUTE_SLICES + max(0, int(queue_depth)) + max(0, int(reader_workers))

    @classmethod
    def assert_probe_fits(cls, *, budget_mb: float, probe_mb: float) -> None:
        """Fail if even 2 probe-sized slices cannot fit under discounted budget."""
        budget = max(float(budget_mb), 0.0)
        probe = max(float(probe_mb), 0.0)
        if budget * cls.SAFETY < cls.COMPUTE_SLICES * probe:
            raise SliceWidthError(
                cls.format_insufficient_memory_message(
                    w_need=0,
                    budget_mb=budget,
                    mb_per_open_day=probe,
                    peak_slices=cls.COMPUTE_SLICES,
                    detail=(
                        f"探针块无法满足回溯双片并存："
                        f"budget({budget:.1f})*{cls.SAFETY} < "
                        f"{cls.COMPUTE_SLICES}*{probe:.1f}MB"
                    ),
                )
            )

    @classmethod
    def format_insufficient_memory_message(
        cls,
        *,
        w_need: int,
        budget_mb: float,
        mb_per_open_day: float,
        peak_slices: int,
        detail: str = "",
    ) -> str:
        """User-facing fail text: memory insufficient + actionable suggestions.

        States memory is insufficient; does **not** ask the user to buy RAM.
        """
        head = (
            detail.strip()
            or (
                f"内存不足以按当前回望与宇宙安全装载切片："
                f"W_need={w_need}，peak_slices={peak_slices}，"
                f"budget={float(budget_mb):.1f}MB，"
                f"mb_per_open_day={float(mb_per_open_day):.4f}"
            )
        )
        return (
            f"{head}\n"
            "即使关闭预读（无并发 reader、无就绪队列）仍无法在本机内存预算内完成。\n"
            "建议任选其一后重试：\n"
            "1. 改用更大周期的 K 线（如日线 → 周线 / 月线）\n"
            "2. 开启股票采样（settings.sampling），缩小同时参与的截面"
            "（会改变回测标的与结论）\n"
            "3. 降低历史需求相关参数，例如 data.min_required_records、"
            "data.history_lookback、data.base.indicators 的 length、"
            "core.lookback_days（若有）"
        )

    @classmethod
    def resolve_initial(
        cls,
        *,
        budget_mb: float,
        probe_mb: float,
        probe_width: int,
        cpu_count: int,
        reserve_cores: int = 1,
        min_required: Optional[int] = None,
        apply_plan_safety: bool = True,
    ) -> SliceMemoryPlan:
        """Initial plan: payload probe MB only; shrink N then R under memory pressure.

        ``apply_plan_safety``：对探针 MB 乘 ``PROBE_PLAN_SAFETY``（偏保守）。
        单元成本路径可关，避免双重放大。
        """
        need = cls.default_min_required(min_required)
        width_probe = max(1, int(probe_width))
        raw_probe = max(float(probe_mb), 1e-6)
        planned_probe = (
            raw_probe * cls.PROBE_PLAN_SAFETY if apply_plan_safety else raw_probe
        )
        cls.assert_probe_fits(budget_mb=budget_mb, probe_mb=planned_probe)

        mb_per_point = planned_probe / float(width_probe)
        readers_cap = cls.reader_workers_from_cpu(
            cpu_count=cpu_count, reserve_cores=reserve_cores
        )
        budget = max(float(budget_mb), 0.0)
        usable = budget * cls.SAFETY

        for readers in range(readers_cap, -1, -1):
            for queue in range(readers, -1, -1):
                peak = cls.peak_slices(queue_depth=queue, reader_workers=readers)
                width = int(math.floor(usable / float(peak) / mb_per_point))
                if width >= need:
                    return SliceMemoryPlan(
                        slice_open_days=width,
                        queue_depth=queue,
                        reader_workers=readers,
                        compute_slices=cls.COMPUTE_SLICES,
                        peak_slices=peak,
                        mb_per_open_day=mb_per_point,
                        min_required=need,
                        budget_mb=budget,
                    )

        peak_min = cls.peak_slices(queue_depth=0, reader_workers=0)
        raise SliceWidthError(
            cls.format_insufficient_memory_message(
                w_need=need,
                budget_mb=budget,
                mb_per_open_day=mb_per_point,
                peak_slices=peak_min,
            )
        )

    @classmethod
    def refine_queue_depth(
        cls,
        *,
        budget_mb: float,
        mb_per_slice: float,
        reader_workers: int,
        current_queue: int,
        t_load_sec: Optional[float] = None,
        t_compute_sec: Optional[float] = None,
    ) -> int:
        """Runtime queue: prefer ceil(t_load/t_compute), clamped by memory at fixed width/R."""
        readers = max(0, int(reader_workers))
        per = max(float(mb_per_slice), 1e-6)
        usable = max(float(budget_mb), 0.0) * cls.SAFETY
        n_max = int(math.floor(usable / per - cls.COMPUTE_SLICES - readers))
        n_max = max(0, n_max)

        if t_load_sec is not None and t_compute_sec is not None:
            load = max(float(t_load_sec), 0.0)
            compute = max(float(t_compute_sec), 1e-9)
            n_ideal = int(math.ceil(load / compute))
            return max(0, min(n_max, n_ideal))

        return max(0, min(n_max, int(current_queue)))

    @classmethod
    def resolve_from_unit_cost(
        cls,
        *,
        budget_mb: float,
        mb_per_open_day: float,
        cpu_count: int,
        reserve_cores: int = 1,
        min_required: Optional[int] = None,
    ) -> SliceMemoryPlan:
        """Same as ``resolve_initial`` when probe_mb = mb_per_open_day * min_required."""
        need = cls.default_min_required(min_required)
        per = max(float(mb_per_open_day), 1e-6)
        probe_mb = per * float(need)
        return cls.resolve_initial(
            budget_mb=budget_mb,
            probe_mb=probe_mb,
            probe_width=need,
            cpu_count=cpu_count,
            reserve_cores=reserve_cores,
            min_required=need,
            apply_plan_safety=False,
        )


__all__ = [
    "SliceMemoryPlan",
    "SliceMemoryPlanner",
    "SliceWidthError",
]

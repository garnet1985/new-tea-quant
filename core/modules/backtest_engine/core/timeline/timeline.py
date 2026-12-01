"""BacktestEngine 时间轴：契约、注入/发布、推进、worker 入口。

职责::

    - Timeline 值对象（points / clip / serialize）
    - 注入：必传 simulation window（start/end）；可选 points 覆盖
      优先级：run(start,end[,timeline]) > set(start,end[,timeline])
    - 建轴：无 points 覆盖时用 CalendarService.load_open_dates(window)
      并校验 window ∈ data.json 系统范围
    - 发布：SharedMemory（失败则嵌入 payload.global）
    - 读取：read_for_job
    - 推进：drive / drive_for_job（调 on_tick）
    - TimelineWorkerExecute：process-pool 可 pickle 入口
"""
from __future__ import annotations

import logging
import pickle
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, ClassVar, Dict, List, Optional, Sequence, Tuple, Union

from core.modules.backtest_engine.core.shared.owned_shared_memory import (
    attach_shared_memory,
    close_and_unlink,
    create_owned_shared_memory,
)

if TYPE_CHECKING:
    from core.modules.backtest_engine.core.shared.types import JobContext, RunCallbacks, TickFn

logger = logging.getLogger(__name__)

TimelineInput = Union["Timeline", Sequence[str], None]
_idle_tick_warned = False


@dataclass(frozen=True)
class Timeline:
    """回测推进轴。

    - ``points``: 有序推进点（日 / 小时 / 事件 id 等，由 ``kind`` 解释）
    - ``start`` / ``end``: 可选裁剪界
    - ``kind``: ``calendar`` | ``clock`` | ``event`` | ``custom``

    类方法负责引擎侧：set window / 可选 points / 探针前发布 / worker 读取。
    """

    # enumerator 等仍可把轴写在 payload["timeline"]
    PAYLOAD_KEY = "timeline"
    # 引擎发布：优先 SHM 引用；失败时整份嵌入
    SHM_KEY = "_engine_timeline_shm"
    EMBEDDED_KEY = "_engine_timeline"

    points: Tuple[str, ...] = field(default_factory=tuple)
    start: str = ""
    end: str = ""
    kind: str = "calendar"
    meta: Dict[str, Any] = field(default_factory=dict)

    # ── 主进程状态（一次 run）──
    _override: ClassVar[Optional["Timeline"]] = None
    _window: ClassVar[Optional[Tuple[str, str]]] = None
    _run_active: ClassVar[bool] = False
    _shm_name: ClassVar[Optional[str]] = None
    _shm_size: ClassVar[int] = 0
    _shm: ClassVar[Any] = None

    # ── 构造 ──

    @classmethod
    def from_points(
        cls,
        points: Sequence[str],
        *,
        start: str = "",
        end: str = "",
        kind: str = "calendar",
        meta: Optional[Dict[str, Any]] = None,
    ) -> "Timeline":
        cleaned = tuple(str(p).strip() for p in points if str(p).strip())
        return cls(
            points=cleaned,
            start=str(start or "").strip(),
            end=str(end or "").strip(),
            kind=str(kind or "calendar").strip() or "calendar",
            meta=dict(meta or {}),
        )

    @classmethod
    def from_dict(cls, raw: Any) -> "Timeline":
        if isinstance(raw, Timeline):
            return raw
        if not isinstance(raw, dict):
            raise ValueError("Timeline.from_dict 需要 dict")
        points = raw.get("points")
        if not isinstance(points, (list, tuple)):
            raise ValueError("Timeline.points 必须是 list/tuple")
        return cls.from_points(
            points,
            start=str(raw.get("start") or ""),
            end=str(raw.get("end") or ""),
            kind=str(raw.get("kind") or "calendar"),
            meta=dict(raw.get("meta") or {})
            if isinstance(raw.get("meta"), dict)
            else {},
        )

    @classmethod
    def normalize(cls, timeline: TimelineInput) -> Optional["Timeline"]:
        if timeline is None:
            return None
        if isinstance(timeline, Timeline):
            if not timeline.points:
                raise ValueError("timeline.points 不能为空")
            return timeline
        points = [str(p).strip() for p in timeline if str(p).strip()]
        if not points:
            raise ValueError("timeline 日期列表不能为空")
        return cls.from_points(points, start=points[0], end=points[-1], kind="calendar")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "points": list(self.points),
            "start": self.start,
            "end": self.end,
            "kind": self.kind,
            "meta": dict(self.meta),
        }

    def clipped(self) -> "Timeline":
        """按 start/end 裁剪 points（空界表示不裁该侧）。

        ``kind=clock`` 且窗界为 ``YYYYMMDD`` 时，按交易日（前 8 位）比较，
        避免 ``…1500 > end`` 误裁掉末日 bars。
        """
        start = self.start
        end = self.end
        if not start and not end:
            return self
        day_bounds = self.kind == "clock" and (
            (not start or len(start) == 8) and (not end or len(end) == 8)
        )
        out: List[str] = []
        for point in self.points:
            key = point[:8] if day_bounds and len(point) >= 8 else point
            s = start
            e = end
            if start and key < s:
                continue
            if end and key > e:
                continue
            out.append(point)
        return Timeline(
            points=tuple(out),
            start=start,
            end=end,
            kind=self.kind,
            meta=dict(self.meta),
        )

    def with_prepended_points(self, extra: Sequence[str]) -> "Timeline":
        prefix = tuple(str(p).strip() for p in extra if str(p).strip())
        if not prefix:
            return self
        return Timeline(
            points=prefix + self.points,
            start=prefix[0],
            end=self.end or (self.points[-1] if self.points else prefix[-1]),
            kind=self.kind,
            meta=dict(self.meta),
        )

    # ── 引擎：注入 window / 可选轴 / 发布 ──

    @classmethod
    def set(
        cls,
        timeline: TimelineInput = None,
        *,
        start: str = "",
        end: str = "",
    ) -> None:
        """注入 simulation window，并可选覆盖 points。应在 ``run`` / 探针前调用。

        ``start`` / ``end`` 必须是已 resolve 的日期（``YYYYMMDD``）。也可在
        ``run(start=, end=)`` 再传；二者至少一处提供。
        """
        if cls._run_active:
            logger.warning(
                "Timeline.set 应在 run/探针前调用；"
                "当前 run 已启动，本次设置不会影响本轮已发布的 timeline"
            )
        s = str(start or "").strip()
        e = str(end or "").strip()
        if s or e:
            if not s or not e:
                raise ValueError("Timeline.set 需要同时提供 start 与 end")
            cls._window = (s, e)
        if timeline is not None:
            normalized = cls.normalize(timeline)
            if normalized is None:
                raise ValueError("Timeline.set(timeline=) 需要非空 Timeline 或日期列表")
            cls._override = normalized
            if cls._window is None and normalized.start and normalized.end:
                cls._window = (normalized.start, normalized.end)
            logger.info(
                "Timeline.set: points=%d start=%s end=%s",
                len(normalized.points),
                (cls._window or ("", ""))[0] or normalized.start,
                (cls._window or ("", ""))[1] or normalized.end,
            )
        elif cls._window is not None:
            logger.info(
                "Timeline.set: window=%s~%s (points 待 run 时由 CalendarService 建)",
                cls._window[0],
                cls._window[1],
            )
        else:
            raise ValueError(
                "Timeline.set 需要 start/end window，或带 start/end 的 timeline"
            )

    @classmethod
    def clear(cls) -> None:
        """清除 Timeline.set 的 window / points 覆盖。"""
        if cls._run_active:
            logger.warning(
                "Timeline.clear 在 run 进行中调用；本轮已发布 timeline 不受影响"
            )
        cls._override = None
        cls._window = None

    @classmethod
    def system_bounds(cls, *, market: str = "") -> Tuple[str, str]:
        """data.json 系统合法窗：default_start_date → latest completed。

        ``market`` 保留给调用方显式传入；空则日历读路径走
        ``MarketRules.resolve_calendar_market_id()``。
        """
        from core.infra.project_context import ProjectContext
        from core.modules.data_manager import DataManager

        _ = market
        data_mgr = DataManager(is_verbose=False)
        cal = data_mgr.service.calendar
        start = str(ProjectContext.config.get_default_start_date() or "").strip()
        end = str(cal.get_latest_completed_trading_date() or "").strip()
        if not start or not end:
            raise ValueError(
                f"data.json 系统窗无效：start={start!r} end={end!r}"
            )
        return start, end

    @classmethod
    def validate_window(cls, start: str, end: str) -> Tuple[str, str]:
        """校验已 resolve 的 window 落在 data.json 系统范围内。"""
        s = str(start or "").strip()
        e = str(end or "").strip()
        if not s or not e:
            raise ValueError(
                "simulation window 必传：需要已 resolve 的 start/end（YYYYMMDD）"
            )
        if s > e:
            raise ValueError(f"window start > end: {s} > {e}")
        bound_start, bound_end = cls.system_bounds()
        if s < bound_start or e > bound_end:
            raise ValueError(
                f"window [{s}, {e}] 超出 data.json 范围 [{bound_start}, {bound_end}]"
            )
        return s, e

    @classmethod
    def from_calendar_window(
        cls,
        start: str,
        end: str,
        *,
        market: str = "",
    ) -> "Timeline":
        """按 window 从 CalendarService 建开市日轴（先校验 data.json 范围）。

        空 ``market`` → ``MarketRules.resolve_calendar_market_id()``。
        """
        from core.modules.data_manager import DataManager
        from core.modules.market_rules import MarketRules

        s, e = cls.validate_window(start, end)
        cal_market = str(market or "").strip() or MarketRules.resolve_calendar_market_id()
        data_mgr = DataManager(is_verbose=False)
        points = list(
            data_mgr.service.calendar.load_open_dates(s, e, market=cal_market) or []
        )
        if not points:
            raise ValueError(
                f"CalendarService 未返回开市日：start={s} end={e} market={cal_market}"
            )
        return cls.from_points(
            points,
            start=s,
            end=e,
            kind="calendar",
            meta={"source": "calendar_service", "market": cal_market},
        )

    @classmethod
    def from_session_bars(
        cls,
        start: str,
        end: str,
        *,
        bar_interval: str = "1d",
        market: str = "",
        session: Optional[Dict[str, Any]] = None,
    ) -> "Timeline":
        """开市日 × MarketRules.session × ``bar_interval`` 生成 tick 轴。

        - ``1d``：等价 ``from_calendar_window``（``kind=calendar``）
        - 亚日：``kind=clock``，points 为 ``YYYYMMDDHHMM``；窗界仍是交易日
        """
        from core.modules.market_rules import MarketRules
        from core.modules.market_rules.core.session_bars import expand_session_bar_times

        s, e = cls.validate_window(start, end)
        interval = str(bar_interval or "1d").strip().lower() or "1d"
        base = cls.from_calendar_window(s, e, market=market)
        if interval in ("1d", "d", "day", "daily"):
            return base

        sess = session
        if sess is None:
            try:
                sess = MarketRules.current().session()
            except Exception:
                mid = str(market or "").strip() or MarketRules.resolve_market_id()
                sess = MarketRules.for_market(mid).session()

        points = expand_session_bar_times(base.points, sess, interval)
        if not points:
            raise ValueError(
                f"from_session_bars 未生成 points：interval={interval!r} "
                f"open_days={len(base.points)}"
            )
        cal_market = str((base.meta or {}).get("market") or market or "").strip()
        return cls.from_points(
            points,
            start=s,
            end=e,
            kind="clock",
            meta={
                "source": "session_bars",
                "market": cal_market,
                "bar_interval": interval,
                "open_date_count": len(base.points),
            },
        )

    @classmethod
    def _resolve_window(
        cls,
        *,
        start: str = "",
        end: str = "",
        timeline_arg: TimelineInput = None,
    ) -> Tuple[str, str]:
        """run(start,end) > set(window) > timeline 上的 start/end > points 首尾。"""
        s = str(start or "").strip()
        e = str(end or "").strip()
        if s and e:
            return s, e
        if s or e:
            raise ValueError("run/set 的 start 与 end 必须成对提供")
        if cls._window is not None:
            return cls._window
        if isinstance(timeline_arg, Timeline):
            if timeline_arg.start and timeline_arg.end:
                return timeline_arg.start, timeline_arg.end
            if timeline_arg.points:
                return timeline_arg.points[0], timeline_arg.points[-1]
        if cls._override is not None:
            if cls._override.start and cls._override.end:
                return cls._override.start, cls._override.end
            if cls._override.points:
                return cls._override.points[0], cls._override.points[-1]
        if timeline_arg is not None and not isinstance(timeline_arg, Timeline):
            points = [str(p).strip() for p in timeline_arg if str(p).strip()]
            if points:
                return points[0], points[-1]
        raise ValueError(
            "simulation window 必传：请在 run(start=, end=) 或 "
            "Timeline.set(start=, end=) / set_timeline(...) 中提供已 resolve 的起止日期"
        )

    @classmethod
    def resolve(
        cls,
        timeline_arg: TimelineInput = None,
        *,
        start: str = "",
        end: str = "",
    ) -> "Timeline":
        """探针前解析：必传 window；可选 points 覆盖；否则 CalendarService 建轴。"""
        window_start, window_end = cls._resolve_window(
            start=start,
            end=end,
            timeline_arg=timeline_arg,
        )
        window_start, window_end = cls.validate_window(window_start, window_end)

        from_run = cls.normalize(timeline_arg)
        source = from_run if from_run is not None else cls._override
        if source is not None:
            effective = cls.from_points(
                source.points,
                start=window_start,
                end=window_end,
                kind=source.kind,
                meta={
                    **dict(source.meta),
                    "window": {"start": window_start, "end": window_end},
                },
            ).clipped()
            if not effective.points:
                raise ValueError(
                    f"timeline points 经 window [{window_start}, {window_end}] 裁剪后为空"
                )
            logger.info(
                "Timeline: 使用覆盖轴 points=%d window=%s~%s",
                len(effective.points),
                window_start,
                window_end,
            )
            return effective

        effective = cls.from_calendar_window(window_start, window_end)
        logger.info(
            "Timeline: CalendarService 建轴 points=%d window=%s~%s",
            len(effective.points),
            window_start,
            window_end,
        )
        return effective

    @classmethod
    def begin_run(
        cls,
        jobs: List[Dict[str, Any]],
        timeline_arg: TimelineInput = None,
        *,
        start: str = "",
        end: str = "",
    ) -> Tuple[List[Dict[str, Any]], "Timeline"]:
        """探针前：解析 → 发布 → stamp jobs。"""
        effective = cls.resolve(timeline_arg, start=start, end=end)
        cls._publish(effective)
        stamped = cls._stamp_jobs(jobs, effective)
        cls._run_active = True
        return stamped, effective

    @classmethod
    def end_run(cls) -> None:
        """run 结束：释放本轮 SHM。"""
        cls._unlink_shm()
        cls._run_active = False

    # ── worker 读 ──

    @classmethod
    def read_for_job(cls, payload: Optional[Dict[str, Any]]) -> Optional["Timeline"]:
        """Worker：读引擎发布的轴（SHM → 嵌入 → payload.timeline）。"""
        if not isinstance(payload, dict):
            return None
        global_block = payload.get("global")
        if isinstance(global_block, dict):
            shm_info = global_block.get(cls.SHM_KEY)
            if isinstance(shm_info, dict):
                timeline = cls._read_shm(shm_info)
                if timeline is not None:
                    return timeline
            embedded = global_block.get(cls.EMBEDDED_KEY)
            if embedded is not None:
                return cls.from_dict(embedded)
        raw = payload.get(cls.PAYLOAD_KEY)
        if raw is None:
            return None
        return cls.from_dict(raw)

    # ── 推进 ──

    @classmethod
    def drive_for_job(
        cls,
        job_context: "JobContext",
        *,
        on_tick: Optional["TickFn"] = None,
    ) -> Dict[str, Any]:
        """读 job 上已发布的轴并推进（仅 on_tick；task complete 由外层生命周期负责）。"""
        timeline = cls.read_for_job(job_context.payload)
        if timeline is None:
            raise ValueError(
                "未找到引擎 timeline：请在探针前 run(start=, end=) / Timeline.set，"
                "或依赖 CalendarService 默认轴"
            )
        return cls.drive(
            job_context,
            timeline,
            on_tick=on_tick,
        )

    @classmethod
    def drive(
        cls,
        job_context: "JobContext",
        timeline: "Timeline",
        *,
        on_tick: Optional["TickFn"] = None,
    ) -> Dict[str, Any]:
        """按 timeline.points 调 on_tick；缺省空转 + warning 一次。"""
        clipped = timeline.clipped()
        if not clipped.points:
            logger.warning(
                "Timeline.drive: 无有效 points（kind=%s start=%s end=%s）",
                timeline.kind,
                timeline.start,
                timeline.end,
            )
            return {"success": True}

        for index, point in enumerate(clipped.points):
            cls._dispatch_tick(job_context, point, index, on_tick=on_tick)
        return {"success": True}

    @classmethod
    def _dispatch_tick(
        cls,
        job_context: "JobContext",
        point: str,
        index: int,
        *,
        on_tick: Optional["TickFn"],
    ) -> None:
        if on_tick is not None:
            on_tick(job_context, point, index)
            return
        global _idle_tick_warned
        if not _idle_tick_warned:
            logger.warning(
                "RunCallbacks.on_tick 未提供：时间轴将空转（仅 warning 一次）"
            )
            _idle_tick_warned = True

    # ── 内部：SHM / stamp ──

    @classmethod
    def _publish(cls, timeline: "Timeline") -> None:
        cls._unlink_shm()
        blob = pickle.dumps(timeline.to_dict(), protocol=pickle.HIGHEST_PROTOCOL)
        try:
            shm = create_owned_shared_memory(blob)
        except (PermissionError, OSError, RuntimeError) as exc:
            logger.warning(
                "SharedMemory 创建失败（%s）：timeline 将整份嵌入 payload.global",
                exc,
            )
            return
        cls._shm = shm
        cls._shm_name = shm.name
        cls._shm_size = len(blob)
        logger.info(
            "Timeline SHM: name=%s size=%d points=%d",
            cls._shm_name,
            cls._shm_size,
            len(timeline.points),
        )

    @classmethod
    def _unlink_shm(cls) -> None:
        close_and_unlink(cls._shm)
        cls._shm = None
        cls._shm_name = None
        cls._shm_size = 0

    @classmethod
    def _stamp_jobs(cls, jobs: list, timeline: "Timeline") -> list:
        stamped = []
        for job in jobs:
            if not isinstance(job, dict):
                stamped.append(job)
                continue
            payload = dict(job.get("payload") or {})
            global_block = dict(payload.get("global") or {})
            if cls._shm_name and cls._shm_size > 0:
                global_block[cls.SHM_KEY] = {
                    "name": cls._shm_name,
                    "size": int(cls._shm_size),
                }
                global_block.pop(cls.EMBEDDED_KEY, None)
            else:
                global_block[cls.EMBEDDED_KEY] = timeline.to_dict()
                global_block.pop(cls.SHM_KEY, None)
            payload["global"] = global_block
            stamped.append({**job, "payload": payload})
        return stamped

    @classmethod
    def _read_shm(cls, shm_info: Dict[str, Any]) -> Optional["Timeline"]:
        name = str(shm_info.get("name") or "").strip()
        size = int(shm_info.get("size") or 0)
        if not name or size <= 0:
            return None
        try:
            shm = attach_shared_memory(name)
        except (FileNotFoundError, OSError):
            return None
        try:
            raw = bytes(shm.buf[:size])
            return cls.from_dict(pickle.loads(raw))
        finally:
            shm.close()


class TimelineWorkerExecute:
    """可 pickle 的 process-pool 入口：``Timeline.drive_for_job`` + on_tick。

    Task start/complete 由 EntityExecutor 生命周期包裹，不在此调用。
    """

    def __init__(self, callbacks: Optional["RunCallbacks"] = None) -> None:
        from core.modules.backtest_engine.core.shared.types import RunCallbacks

        self.callbacks = callbacks or RunCallbacks()

    def __call__(self, job_context: "JobContext") -> Dict[str, Any]:
        return Timeline.drive_for_job(
            job_context,
            on_tick=self.callbacks.on_tick,
        )


__all__ = ["Timeline", "TimelineInput", "TimelineWorkerExecute"]

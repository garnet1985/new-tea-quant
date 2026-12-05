"""Strategy pipeline progress — shared step ratio + disk persistence.

One submit = one pipeline. Steps are internal phases (load / dispatch /
execute / report), not enum/price/portfolio (those are pipeline names).

Callers bind a pipeline for the job thread, then drive lifecycle / ticks.
With no bind, classmethods are no-ops (CLI without progress file).
"""

from __future__ import annotations

import logging
from contextlib import contextmanager
from contextvars import ContextVar, Token
from datetime import datetime, timezone
from typing import Any, Dict, Iterator, List, Optional

from .progress_recorder import ProgressRecorder

logger = logging.getLogger(__name__)

_SCHEMA = "strategy_pipeline_v1"
_BOUND: ContextVar[Optional["PipelineProgress"]] = ContextVar(
    "strategy_pipeline_progress", default=None
)

# Running with no disk update for this long → read path marks failed (UI escape).
_STALE_AFTER_SEC = 30 * 60

_STEPS: tuple[str, ...] = ("load", "dispatch", "execute", "report")

# 战役归因、滚动对照专用名：须与 enum/price/portfolio 区分，避免嵌套 simulate 抢进度。
ATTRIBUTE_PIPELINE = "attribute"
ROLLING_PIPELINE = "rolling"

# 这些阶段对部分流水线没有工作，不写进进度。
_SKIPPED_STEPS: Dict[str, tuple[str, ...]] = {
    ATTRIBUTE_PIPELINE: ("dispatch",),
    ROLLING_PIPELINE: ("load", "dispatch"),
}

# 阶段权重（同级求和归一）：调度合计 10%（load+dispatch）/ 执行 85% / 报告 5%。
# 跳过某步时其余权重按比例占满（infra Progress 按 weight 加权）。
_STEP_WEIGHTS: Dict[str, float] = {
    "load": 5.0,
    "dispatch": 5.0,
    "execute": 85.0,
    "report": 5.0,
}

_STEP_KEYS: Dict[str, str] = {
    "load": "strategy.progress.step.load",
    "dispatch": "strategy.progress.step.dispatch",
    "execute": "strategy.progress.step.execute",
    "report": "strategy.progress.step.report",
}

_STEP_KEYS_BY_PIPELINE: Dict[str, Dict[str, str]] = {
    ATTRIBUTE_PIPELINE: {
        "load": "strategy.progress.attribute.step.load",
        "dispatch": "strategy.progress.attribute.step.dispatch",
        "execute": "strategy.progress.attribute.step.execute",
        "report": "strategy.progress.attribute.step.report",
    },
    ROLLING_PIPELINE: {
        "load": "strategy.progress.rolling.step.load",
        "dispatch": "strategy.progress.rolling.step.dispatch",
        "execute": "strategy.progress.rolling.step.execute",
        "report": "strategy.progress.rolling.step.report",
    },
}

_PIPELINE_KEYS: Dict[str, str] = {
    "enum": "strategy.progress.pipeline.enum",
    "price": "strategy.progress.pipeline.price",
    "portfolio": "strategy.progress.pipeline.portfolio",
    ATTRIBUTE_PIPELINE: "strategy.progress.pipeline.attribute",
    ROLLING_PIPELINE: "strategy.progress.pipeline.rolling",
}

_TERMINAL = frozenset({"completed", "failed", "cancelled"})


def _progress_root_id(strategy_key: str, pipeline_id: str) -> str:
    from core.infra.progress import Progress

    return Progress.tree.safe_id(f"pipeline-{strategy_key}-{pipeline_id}") or "pipeline"


class PipelineProgress:
    """Weighted pipeline progress service (compute + ProgressRecorder IO)."""

    def __init__(
        self,
        strategy_key: str,
        pipeline_id: str,
        *,
        doc: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.strategy_key = str(strategy_key or "").strip()
        self.pipeline_id = str(pipeline_id or "").strip()
        self._doc: Dict[str, Any] = dict(doc or {})
        self._exec_wave_total: Optional[int] = None
        self._exec_wave_done: int = 0

    # ── bind / lookup ─────────────────────────────────────────────

    @classmethod
    def current(cls) -> Optional["PipelineProgress"]:
        return _BOUND.get()

    @classmethod
    @contextmanager
    def bind(cls, strategy_key: str, pipeline_id: str) -> Iterator["PipelineProgress"]:
        inst = cls.load(strategy_key, pipeline_id)
        if inst is None:
            raise FileNotFoundError(
                f"pipeline progress not seeded: {strategy_key!r} / {pipeline_id!r}"
            )
        token: Token = _BOUND.set(inst)
        try:
            yield inst
        finally:
            _BOUND.reset(token)

    @classmethod
    def load(cls, strategy_key: str, pipeline_id: str) -> Optional["PipelineProgress"]:
        sn = str(strategy_key or "").strip()
        pid = str(pipeline_id or "").strip()
        if not sn or not pid:
            return None
        raw = ProgressRecorder.for_strategy_workbench_run(sn, pid).get_progress()
        if not isinstance(raw, dict) or raw.get("schema") != _SCHEMA:
            return None
        return cls(sn, pid, doc=raw)

    @staticmethod
    def pipeline_description(pipeline_name: str) -> str:
        from core.infra.locale import Locale

        key = str(pipeline_name or "").strip()
        locale_key = _PIPELINE_KEYS.get(key)
        return Locale.t(locale_key) if locale_key else key

    @staticmethod
    def step_description(step_name: str, *, pipeline_name: str = "") -> str:
        from core.infra.locale import Locale

        key = str(step_name or "").strip()
        pname = str(pipeline_name or "").strip()
        by_pipe = _STEP_KEYS_BY_PIPELINE.get(pname) or {}
        locale_key = by_pipe.get(key) or _STEP_KEYS.get(key)
        return Locale.t(locale_key) if locale_key else key

    # ── seed / terminal writes (always keyed; no bind required) ───

    @classmethod
    def seed(
        cls,
        strategy_key: str,
        pipeline_id: str,
        *,
        pipeline_name: str,
        pipeline_description: Optional[str] = None,
    ) -> Dict[str, Any]:
        sn = str(strategy_key or "").strip()
        pid = str(pipeline_id or "").strip()
        name = str(pipeline_name or "").strip()
        desc = (
            str(pipeline_description).strip()
            if pipeline_description is not None
            else cls.pipeline_description(name)
        )
        doc: Dict[str, Any] = {
            "schema": _SCHEMA,
            "pipeline_id": pid,
            "pipeline_name": name,
            "pipeline_description": desc,
            "strategy_key": sn,
            "status": "queued",
            "progress": 0.0,
            "step": None,
            "completed_steps": [],
            "error": None,
            "result": None,
        }
        cls(sn, pid, doc=doc)._save()
        return dict(doc)

    def mark_running(self) -> None:
        if self._status() in _TERMINAL:
            return
        self._doc["status"] = "running"
        self._doc["error"] = None
        self._save()

    def enter_step(self, step_name: str) -> None:
        if self._status() in _TERMINAL:
            return
        name = str(step_name or "").strip()
        if not name:
            return
        self._finalize_current_step()
        pname = str(self._doc.get("pipeline_name") or "").strip()
        self._doc["status"] = "running"
        self._doc["step"] = {
            "name": name,
            "description": self.step_description(name, pipeline_name=pname),
            "progress": 0.0,
            "counters": None,
        }
        if name == "execute":
            self._exec_wave_total = None
            self._exec_wave_done = 0
        self._save()

    def complete_step(self, step_name: Optional[str] = None) -> None:
        if self._status() in _TERMINAL:
            return
        cur = self._doc.get("step")
        if not isinstance(cur, dict):
            return
        if step_name and str(cur.get("name") or "") != str(step_name).strip():
            return
        cur["progress"] = 100.0
        cur["counters"] = None
        self._doc["step"] = cur
        self._finalize_current_step()
        self._save()

    def tick_execute(
        self,
        done: int,
        total: int,
        *,
        description: Optional[str] = None,
        counter_done: Optional[int] = None,
        counter_total: Optional[int] = None,
    ) -> None:
        if self._status() in _TERMINAL:
            return
        cur = self._doc.get("step")
        if not isinstance(cur, dict) or str(cur.get("name") or "") != "execute":
            self.enter_step("execute")
            cur = self._doc.get("step")
        if not isinstance(cur, dict):
            return

        d = max(0, int(done))
        t = max(0, int(total))
        # New BE wave (total changed or counter reset): keep step pct monotonic.
        if self._exec_wave_total is not None and (
            t != self._exec_wave_total or d < self._exec_wave_done
        ):
            try:
                prev = float(cur.get("progress") or 0.0)
            except (TypeError, ValueError):
                prev = 0.0
            # Close previous wave at least to its last ratio floor.
            cur["progress"] = max(prev, 0.0)
        self._exec_wave_total = t
        self._exec_wave_done = d

        ratio = 1.0 if t <= 0 and d > 0 else (float(d) / float(t) if t > 0 else 0.0)
        ratio = max(0.0, min(1.0, ratio))
        new_pct = round(ratio * 100.0, 2)
        try:
            old_pct = float(cur.get("progress") or 0.0)
        except (TypeError, ValueError):
            old_pct = 0.0
        cur["progress"] = max(old_pct, new_pct)
        # 进度轴 done/total 可与 UI 计数器分离（如选仓占前半轴、计数仍显示 i/选仓日）
        cd = d if counter_done is None else max(0, int(counter_done))
        ct = t if counter_total is None else max(0, int(counter_total))
        cur["counters"] = {"done": cd, "total": ct}
        label = str(description or "").strip()
        cur["description"] = label or self.step_description(
            "execute",
            pipeline_name=str(self._doc.get("pipeline_name") or ""),
        )
        self._doc["step"] = cur
        self._doc["status"] = "running"
        self._save()

    def complete(self, *, result: Optional[Dict[str, Any]] = None) -> None:
        if self._status() == "cancelled":
            return
        self._finalize_current_step()
        # Ensure remaining planned steps are marked completed for interrupt clarity.
        done_names = {
            str(x.get("name") or "")
            for x in (self._doc.get("completed_steps") or [])
            if isinstance(x, dict)
        }
        pname = str(self._doc.get("pipeline_name") or "").strip()
        for name in _STEPS:
            if name not in done_names:
                self._doc.setdefault("completed_steps", []).append(
                    {
                        "name": name,
                        "description": self.step_description(
                            name, pipeline_name=pname
                        ),
                    }
                )
                done_names.add(name)
        self._doc["step"] = None
        self._doc["status"] = "completed"
        self._doc["progress"] = 100.0
        self._doc["error"] = None
        if result is not None:
            self._doc["result"] = dict(result)
        self._save()

    def fail(self, message: str) -> None:
        from core.infra.locale import Locale

        if self._status() in ("completed", "cancelled"):
            return
        msg = str(message or "").strip() or Locale.t("strategy.progress.failed")
        self._doc["status"] = "failed"
        self._doc["error"] = msg
        self._save()

    def cancel(self, message: Optional[str] = None) -> None:
        from core.infra.locale import Locale

        if self._status() in ("completed", "failed"):
            return
        fallback = Locale.t("strategy.progress.cancelled")
        self._doc["status"] = "cancelled"
        self._doc["error"] = str(message or "").strip() or fallback
        self._save()

    def to_dict(self) -> Dict[str, Any]:
        return dict(self._doc)

    # ── classmethod facades (bound thread) ────────────────────────

    @classmethod
    def mark_running_bound(cls) -> None:
        cur = cls.current()
        if cur is not None:
            cur.mark_running()

    @classmethod
    def enter_step_bound(cls, step_name: str) -> None:
        cur = cls.current()
        if cur is not None:
            cur.enter_step(step_name)

    @classmethod
    def complete_step_bound(cls, step_name: Optional[str] = None) -> None:
        cur = cls.current()
        if cur is not None:
            cur.complete_step(step_name)

    @classmethod
    def tick_execute_bound(
        cls,
        done: int,
        total: int,
        *,
        description: Optional[str] = None,
        counter_done: Optional[int] = None,
        counter_total: Optional[int] = None,
    ) -> None:
        cur = cls.current()
        if cur is not None:
            cur.tick_execute(
                done,
                total,
                description=description,
                counter_done=counter_done,
                counter_total=counter_total,
            )

    @classmethod
    def tick_from_run_progress(cls, progress: Any) -> None:
        cur = cls.current()
        if cur is None or progress is None:
            return
        try:
            done = int(getattr(progress, "finished", 0) or 0)
            total = int(getattr(progress, "total", 0) or 0)
        except (TypeError, ValueError):
            return
        cur.tick_execute(done, total)

    @classmethod
    def drives_pipeline(cls, pipeline_name: str) -> bool:
        """True when bound progress belongs to this pipeline name."""
        cur = cls.current()
        if cur is None:
            return False
        return str(cur._doc.get("pipeline_name") or "") == str(pipeline_name or "").strip()

    @classmethod
    def get(
        cls,
        strategy_key: str,
        pipeline_id: str,
        *,
        apply_stale: bool = True,
    ) -> Optional[Dict[str, Any]]:
        inst = cls.load(strategy_key, pipeline_id)
        if inst is None:
            return None
        if apply_stale:
            inst._maybe_mark_stale()
        return inst.to_dict()

    # ── internals ─────────────────────────────────────────────────

    def _status(self) -> str:
        return str(self._doc.get("status") or "").strip().lower()

    def _finalize_current_step(self) -> None:
        cur = self._doc.get("step")
        if not isinstance(cur, dict):
            return
        name = str(cur.get("name") or "").strip()
        if not name:
            self._doc["step"] = None
            return
        completed = list(self._doc.get("completed_steps") or [])
        # Avoid duplicate tail when re-entering after partial finalize.
        if not (
            completed
            and isinstance(completed[-1], dict)
            and str(completed[-1].get("name") or "") == name
        ):
            completed.append(
                {
                    "name": name,
                    "description": str(
                        cur.get("description")
                        or self.step_description(
                            name,
                            pipeline_name=str(
                                self._doc.get("pipeline_name") or ""
                            ),
                        )
                    ),
                }
            )
        self._doc["completed_steps"] = completed
        self._doc["step"] = None

    def _active_steps(self) -> List[str]:
        name = str(self._doc.get("pipeline_name") or "").strip()
        skipped = set(_SKIPPED_STEPS.get(name, ()))
        return [step for step in _STEPS if step not in skipped]

    def _maybe_mark_stale(self) -> None:
        if self._status() != "running":
            return
        raw_ts = self._doc.get("updated_at")
        if not raw_ts:
            return
        try:
            ts = datetime.fromisoformat(str(raw_ts).replace("Z", "+00:00"))
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
            age = (datetime.now(timezone.utc) - ts).total_seconds()
        except Exception:
            return
        if age < _STALE_AFTER_SEC:
            return
        logger.warning(
            "pipeline progress stale strategy=%s id=%s age_sec=%.0f",
            self.strategy_key,
            self.pipeline_id,
            age,
        )
        from core.infra.locale import Locale

        self.fail(Locale.t("strategy.progress.stale"))

    def _save(self) -> None:
        ratio = self._publish_shared()
        status = self._status()
        if status == "completed":
            self._doc["progress"] = 100.0
        elif status not in ("failed", "cancelled", "queued") and ratio is not None:
            self._doc["progress"] = round(max(0.0, min(1.0, ratio)) * 100.0, 2)
        ProgressRecorder.for_strategy_workbench_run(
            self.strategy_key, self.pipeline_id
        ).record(self._doc)

    def _publish_shared(self) -> Optional[float]:
        """把有效阶段写进公用进度。结果和阶段说明仍留在工作台文件。"""
        from core.infra.progress import Progress

        status = self._status()
        if status == "queued":
            return None
        root = _progress_root_id(self.strategy_key, self.pipeline_id)
        job = str(self._doc.get("pipeline_name") or "pipeline")
        active = self._active_steps()
        steps = [
            {
                "id": f"{root}:{name}",
                "label": self.step_description(name, pipeline_name=job),
                "weight": float(_STEP_WEIGHTS.get(name, 1.0)),
            }
            for name in active
        ]
        existing = Progress.read(root)
        have = [str(item.get("id") or "") for item in (existing or {}).get("steps") or []]
        want = [item["id"] for item in steps]
        if (
            existing is None
            or str(existing.get("status") or "") in _TERMINAL
            or str(existing.get("job") or "") != job
            or have != want
        ):
            Progress.start(
                root,
                job=job,
                label=str(self._doc.get("pipeline_description") or self.pipeline_description(job)),
                steps=steps,
            )

        done_names = {
            str(item.get("name") or "")
            for item in (self._doc.get("completed_steps") or [])
            if isinstance(item, dict)
        }
        current = self._doc.get("step") if isinstance(self._doc.get("step"), dict) else {}
        current_name = str(current.get("name") or "").strip()
        source = self.strategy_key or self.pipeline_id
        for name in active:
            node_id = f"{root}:{name}"
            if status == "completed" or name in done_names:
                Progress.finish(node_id)
                continue
            if name != current_name or status in ("failed", "cancelled"):
                continue
            if name == "execute":
                counters = current.get("counters") or {}
                done = int(counters.get("done") or 0) if isinstance(counters, dict) else 0
                total = int(counters.get("total") or 0) if isinstance(counters, dict) else 0
                detail = str(current.get("description") or "").strip()
                if total > 0:
                    Progress.tick(
                        node_id,
                        done,
                        total,
                        source=source,
                        detail=detail or None,
                        log=False,
                    )
                    continue
            Progress.tick(node_id, 0, 1, source=source, log=False)

        snap = Progress.read(root)
        ratio = float(snap.get("ratio") or 0) if isinstance(snap, dict) else None
        detail = str(self._doc.get("error") or "").strip()
        if status == "completed":
            Progress.finish(root)
            return 1.0
        if status == "failed":
            if current_name in active and current_name not in done_names:
                Progress.fail(f"{root}:{current_name}", detail=detail)
            Progress.fail(root, detail=detail)
            return None
        if status == "cancelled":
            if current_name in active and current_name not in done_names:
                Progress.cancel(f"{root}:{current_name}", detail=detail)
            Progress.cancel(root, detail=detail)
            return None
        return ratio


__all__ = ["ATTRIBUTE_PIPELINE", "PipelineProgress"]

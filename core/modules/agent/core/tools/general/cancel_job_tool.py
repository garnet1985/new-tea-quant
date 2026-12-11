"""cancel_job：仅取消尚未开跑的 pending；running 诚实拒绝。"""

from __future__ import annotations

from typing import Any, Dict

from core.infra.job_pipeline import JobPipeline
from core.infra.job_pipeline.contracts import JobStatus


def cancel_job(arguments: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """按 task_id / job_id 尝试取消。

    - pending：从队列删除，返回已取消。
    - running：不请求协作取消、不假装能停，明确告知已开跑无法停下。
    """
    args = arguments if isinstance(arguments, dict) else {}
    job_id = str(args.get("task_id") or args.get("job_id") or "").strip()
    if not job_id:
        return {
            "ok": False,
            "cancelled": False,
            "outcome": "invalid",
            "error": "需要 task_id（启动类工具返回的任务 id）",
        }

    running = JobPipeline.get_running_job()
    if running and str(running.get("job_id") or "") == job_id:
        label = str(running.get("label") or running.get("kind") or "").strip()
        return {
            "ok": False,
            "cancelled": False,
            "outcome": "already_running",
            "task_id": job_id,
            "kind": running.get("kind"),
            "label": label,
            "status": str(running.get("status") or "running"),
            "error": "该任务已经开始跑了，无法停下。只能等它跑完，或等管道坞标「已卡住」后再放弃清槽。",
            "note": "不要告诉用户「已取消」或「正在停止」。如实说已经开跑、停不了。",
        }

    pending = _find_pending(job_id)
    if pending is None:
        return {
            "ok": False,
            "cancelled": False,
            "outcome": "not_found",
            "task_id": job_id,
            "error": (
                "管道里找不到该任务：可能已结束，或从未入队。"
                "若它其实已在本机开跑，同样无法真正停下。"
            ),
            "note": "不要声称已取消。可建议用 read_progress 看是否还在跑。",
        }

    result = JobPipeline.cancel(job_id)
    # 极端竞态：cancel 瞬间变成 running 并写了协作旗——仍按「停不了」诚实回报
    if result.get("cancel_requested"):
        return {
            "ok": False,
            "cancelled": False,
            "outcome": "already_running",
            "task_id": job_id,
            "error": "取消时任务已开始跑，无法真正停下。",
            "note": "不要告诉用户「已取消」或「正在停止」。",
        }
    if not result.get("cancelled"):
        return {
            "ok": False,
            "cancelled": False,
            "outcome": "failed",
            "task_id": job_id,
            "error": str(result.get("reason") or "取消失败"),
        }

    job = result.get("job") if isinstance(result.get("job"), dict) else pending
    return {
        "ok": True,
        "cancelled": True,
        "outcome": "removed_from_queue",
        "task_id": job_id,
        "kind": (job or {}).get("kind"),
        "label": str((job or {}).get("label") or ""),
        "message": "任务还没开始跑，已从队列里取消。",
        "note": "可以向用户确认：尚未开跑，已从队列取消。",
    }


def _find_pending(job_id: str) -> Dict[str, Any] | None:
    needle = str(job_id or "").strip()
    for row in JobPipeline.list_jobs():
        if str(row.get("job_id") or "") != needle:
            continue
        status = str(row.get("status") or "").strip().lower()
        if status == JobStatus.PENDING or status == "pending":
            return dict(row)
    return None

"""cancel_job：pending 真取消；running 诚实拒绝。"""

from __future__ import annotations

from core.modules.agent_legacy.core.code.tools.general import cancel_job_tool as mod
from core.modules.agent_legacy.core.code.tools.tool_catalog import ToolCatalog
from core.modules.agent_legacy.core.code.tools.tool_runner import run_tool


def test_cancel_job_running_refuses_without_pipeline_cancel(monkeypatch) -> None:
    calls: list[str] = []

    monkeypatch.setattr(
        mod.JobPipeline,
        "get_running_job",
        staticmethod(
            lambda: {
                "job_id": "enum-abc",
                "kind": "strategy_run",
                "label": "机会盘点",
                "status": "running",
            }
        ),
    )

    def _cancel(_jid: str):
        calls.append("cancel")
        return {"cancelled": True, "cancel_requested": True}

    monkeypatch.setattr(mod.JobPipeline, "cancel", staticmethod(_cancel))

    out = mod.cancel_job({"task_id": "enum-abc"})
    assert out["ok"] is False
    assert out["cancelled"] is False
    assert out["outcome"] == "already_running"
    assert "无法停下" in str(out.get("error") or "")
    assert calls == []


def test_cancel_job_pending_removes_from_queue(monkeypatch) -> None:
    monkeypatch.setattr(mod.JobPipeline, "get_running_job", staticmethod(lambda: None))
    monkeypatch.setattr(
        mod.JobPipeline,
        "list_jobs",
        staticmethod(
            lambda: [
                {
                    "job_id": "renew-xyz",
                    "kind": "data_renew",
                    "label": "更新数据",
                    "status": "pending",
                }
            ]
        ),
    )
    monkeypatch.setattr(
        mod.JobPipeline,
        "cancel",
        staticmethod(
            lambda jid: {
                "cancelled": True,
                "job_id": jid,
                "job": {"job_id": jid, "kind": "data_renew", "label": "更新数据"},
            }
        ),
    )

    out = mod.cancel_job({"task_id": "renew-xyz"})
    assert out["ok"] is True
    assert out["cancelled"] is True
    assert out["outcome"] == "removed_from_queue"
    assert "队列" in str(out.get("message") or "")


def test_cancel_job_not_found(monkeypatch) -> None:
    monkeypatch.setattr(mod.JobPipeline, "get_running_job", staticmethod(lambda: None))
    monkeypatch.setattr(mod.JobPipeline, "list_jobs", staticmethod(lambda: []))

    out = mod.cancel_job({"task_id": "missing"})
    assert out["ok"] is False
    assert out["outcome"] == "not_found"


def test_cancel_job_race_to_running_stays_honest(monkeypatch) -> None:
    monkeypatch.setattr(mod.JobPipeline, "get_running_job", staticmethod(lambda: None))
    monkeypatch.setattr(
        mod.JobPipeline,
        "list_jobs",
        staticmethod(
            lambda: [
                {
                    "job_id": "scan-1",
                    "kind": "strategy_scan",
                    "status": "pending",
                }
            ]
        ),
    )
    monkeypatch.setattr(
        mod.JobPipeline,
        "cancel",
        staticmethod(
            lambda _jid: {
                "cancelled": True,
                "cancel_requested": True,
                "job_id": "scan-1",
            }
        ),
    )

    out = mod.cancel_job({"task_id": "scan-1"})
    assert out["ok"] is False
    assert out["outcome"] == "already_running"


def test_runner_wires_cancel_job(monkeypatch) -> None:
    monkeypatch.setattr(mod.JobPipeline, "get_running_job", staticmethod(lambda: None))
    monkeypatch.setattr(mod.JobPipeline, "list_jobs", staticmethod(lambda: []))
    spec = ToolCatalog().get("cancel_job")
    assert spec is not None and spec.implemented
    out = run_tool(ToolCatalog(), "cancel_job", {"task_id": "x"})
    assert out.get("outcome") == "not_found"

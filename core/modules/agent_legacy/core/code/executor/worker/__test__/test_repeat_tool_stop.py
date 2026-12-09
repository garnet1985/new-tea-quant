"""Worker：已试板审查、软换路、无进展预算、同名乱逛闸。"""

from __future__ import annotations

from typing import List

import pytest

from core.modules.agent_legacy.core.code.conf.conf import (
    WORKER_NO_PROGRESS_LIMIT,
    WORKER_REPEAT_TOOL_NAME_LIMIT,
)
from core.modules.agent_legacy.core.code.executor.worker import pipeline as worker
from core.modules.agent_legacy.core.code.tools.tool_catalog import ToolCatalog


def test_tool_call_fingerprint_stable_key_order() -> None:
    a = worker.tool_call_fingerprint("list_dir", {"path": "a", "b": 1})
    b = worker.tool_call_fingerprint("list_dir", {"b": 1, "path": "a"})
    assert a == b
    assert a != worker.tool_call_fingerprint("list_dir", {"path": "b"})


def test_normalize_list_dir_path_slash() -> None:
    a = worker._normalize_tool_arguments("list_dir", {"path": "strategies/"})
    b = worker._normalize_tool_arguments("list_dir", {"path": "strategies"})
    assert a["path"] == b["path"] == "strategies"
    assert worker.tool_call_fingerprint("list_dir", a) == worker.tool_call_fingerprint(
        "list_dir", b
    )


def test_worker_soft_reroutes_then_hard_stops_on_same_fingerprint(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = {"ask": 0, "tool": 0}
    saw = {"reroute": 0, "board": 0}

    def fake_ask(messages, **_kwargs):
        calls["ask"] += 1
        blob = "\n".join(str(m.get("content") or "") for m in messages)
        if "本轮已试工具：" in blob:
            saw["board"] += 1
        if "禁止再调用同一组合" in blob or "换路线" in blob:
            saw["reroute"] += 1
        return '{"tool":"list_dir","arguments":{"path":"."}}'

    def fake_use_tool(_catalog, name, arguments):
        calls["tool"] += 1
        return {
            "ok": True,
            "tool": name,
            "path": arguments.get("path") or ".",
            "count": 1,
            "entries": [{"name": "demo", "kind": "dir"}],
        }

    monkeypatch.setattr(worker, "ask", fake_ask)
    monkeypatch.setattr(worker, "use_tool", fake_use_tool)
    monkeypatch.setattr(
        worker, "worker_system_prompt", lambda _catalog, **_kw: "sys"
    )

    out = worker.run(
        ToolCatalog(),
        "看看目录",
        memory=[],
        max_steps=20,
        session_id="t",
        provider_id="deepseek",
    )
    assert "连续多次" in out["reply"]
    assert calls["tool"] == 1
    assert calls["ask"] == 3
    assert saw["reroute"] >= 1
    assert saw["board"] >= 1


def test_worker_no_progress_budget_on_empty_reply(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = {"ask": 0}

    def fake_ask(messages, **_kwargs):
        calls["ask"] += 1
        return '{"reply":""}'

    monkeypatch.setattr(worker, "ask", fake_ask)
    monkeypatch.setattr(
        worker, "worker_system_prompt", lambda _catalog, **_kw: "sys"
    )

    out = worker.run(
        ToolCatalog(),
        "你好",
        memory=[],
        max_steps=20,
        session_id="t",
        provider_id="deepseek",
    )
    assert "空转" in out["reply"]
    # 每次空 reply 计无进展；超限后停（不再继续 ask）
    assert calls["ask"] == WORKER_NO_PROGRESS_LIMIT + 1
    # 空转停住须挂待确认，避免下一句「执行」丢任务
    from core.modules.agent_legacy.core.code.memory.task_memory import get_task

    task = get_task("t")
    assert task is not None
    assert task.get("pending") == "awaiting_plan_confirm"


def test_worker_stops_on_same_tool_name_wander(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = {"ask": 0, "tool": 0}
    paths: List[str] = []

    def fake_ask(messages, **_kwargs):
        calls["ask"] += 1
        path = f"p{calls['ask']}"
        paths.append(path)
        return '{"tool":"list_dir","arguments":{"path":"%s"}}' % path

    def fake_use_tool(_catalog, name, arguments):
        calls["tool"] += 1
        return {"ok": True, "tool": name, "path": arguments.get("path"), "count": 0}

    monkeypatch.setattr(worker, "ask", fake_ask)
    monkeypatch.setattr(worker, "use_tool", fake_use_tool)
    monkeypatch.setattr(
        worker, "worker_system_prompt", lambda _catalog, **_kw: "sys"
    )

    out = worker.run(
        ToolCatalog(),
        "到处看看",
        memory=[],
        max_steps=40,
        session_id="t",
        provider_id="deepseek",
    )
    assert "连续多次" in out["reply"] or "空转" in out["reply"]
    # 成功的不同 path 会清零 no_progress，最终应撞名称连击闸
    assert calls["tool"] == WORKER_REPEAT_TOOL_NAME_LIMIT
    assert calls["ask"] == WORKER_REPEAT_TOOL_NAME_LIMIT + 1

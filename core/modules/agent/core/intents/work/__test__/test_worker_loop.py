"""Worker LLM 环：指纹、软换路、无进展预算、同名乱逛闸。"""

from __future__ import annotations

from typing import List

import pytest

from core.modules.agent.core.policy.conf import (
    WORKER_NO_PROGRESS_LIMIT,
    WORKER_REPEAT_TOOL_NAME_LIMIT,
)
from core.modules.agent.core.intents.work import worker_loop as worker
from core.modules.agent.core.tools.tool_catalog import ToolCatalog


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
        session_id="t_fp",
        provider_id="deepseek",
    )
    assert "连续多次" in out["reply"]
    assert calls["tool"] == 1
    assert calls["ask"] == 3
    assert saw["reroute"] >= 1
    assert saw["board"] >= 1


def test_worker_no_progress_budget_on_empty_reply(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    from core.modules.agent.core.infra.memory import session_store as store
    from core.modules.agent.core.infra.memory.task_memory import get_task

    monkeypatch.setattr(store, "sessions_root", lambda: tmp_path / "sessions")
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
        session_id="t_empty",
        provider_id="deepseek",
    )
    assert "空转" in out["reply"]
    assert calls["ask"] == WORKER_NO_PROGRESS_LIMIT + 1
    task = get_task("t_empty")
    assert task is not None
    assert task.get("pending") == "awaiting_plan_confirm"


def test_worker_stops_on_same_tool_name_wander(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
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
        session_id="t_wander",
        provider_id="deepseek",
    )
    assert "连续多次" in out["reply"] or "空转" in out["reply"]
    assert calls["tool"] == WORKER_REPEAT_TOOL_NAME_LIMIT
    assert calls["ask"] == WORKER_REPEAT_TOOL_NAME_LIMIT + 1

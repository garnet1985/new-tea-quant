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


def test_tool_name_streak_key_splits_ops_actions() -> None:
    assert worker._tool_name_streak_key("list_dir", {"path": "a"}) == "list_dir"
    assert (
        worker._tool_name_streak_key("strategy_ops", {"action": "create", "key": "x"})
        == "strategy_ops:create"
    )
    assert (
        worker._tool_name_streak_key("strategy_ops", {"action": "write", "key": "x"})
        == "strategy_ops:write"
    )


def test_tool_name_streak_key_splits_read_report_layers() -> None:
    """read_report 按 kind+layers+version 拆连击键：多层连读是合法流水线。"""
    a = worker._tool_name_streak_key(
        "read_report", {"kind": "execution", "layers": ["enum", "price"]}
    )
    b = worker._tool_name_streak_key(
        "read_report", {"kind": "execution", "layers": ["price", "enum"]}
    )
    assert a == b  # layers 排序无关
    c = worker._tool_name_streak_key(
        "read_report", {"kind": "execution", "layers": ["enum"]}
    )
    assert a != c
    d = worker._tool_name_streak_key(
        "read_report", {"kind": "execution", "layers": ["enum"], "version_id": "2"}
    )
    assert c != d
    assert worker._tool_name_streak_key("read_report", {}) == "read_report"


def test_worker_multilayer_reports_not_killed_by_name_streak(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    """根因 A：enum→price→portfolio→rolling 四连读不得被同名连击闸误杀。"""
    from core.modules.agent.core.infra.memory import session_store as store

    monkeypatch.setattr(store, "sessions_root", lambda: tmp_path / "sessions")
    calls = {"ask": 0, "tool": 0}
    seq = [
        '{"tool":"read_report","arguments":{"kind":"execution","layers":["enum"]}}',
        '{"tool":"read_report","arguments":{"kind":"execution","layers":["price"]}}',
        '{"tool":"read_report","arguments":{"kind":"execution","layers":["portfolio"]}}',
        '{"tool":"read_report","arguments":{"kind":"execution","layers":["rolling"]}}',
        '{"action":"deliver","reply":"四层已读完：机会 12，收益 9%。"}',
    ]

    def fake_ask(_messages, **_kwargs):
        i = calls["ask"]
        calls["ask"] += 1
        return seq[min(i, len(seq) - 1)]

    def fake_use_tool(_catalog, name, arguments):
        calls["tool"] += 1
        layers = arguments.get("layers") or []
        return {
            "ok": True,
            "kind": "execution",
            "status": "completed",
            "summary": {"total_opportunities": 12},
            "layers": {
                str(layer): {"ok": True, "summary": {"total_opportunities": 12}}
                for layer in layers
            },
        }

    monkeypatch.setattr(worker, "ask", fake_ask)
    monkeypatch.setattr(worker, "use_tool", fake_use_tool)
    monkeypatch.setattr(
        worker, "worker_system_prompt", lambda _catalog, **_kw: "sys"
    )

    out = worker.run(
        ToolCatalog(),
        "读四层报告",
        memory=[],
        max_steps=20,
        session_id="t_multi_report",
        provider_id="deepseek",
        work_lane="strategy",
        work_kind="run.simulate",
        pending_intent="confirm",
    )
    assert out["reply"] == "四层已读完：机会 12，收益 9%。"
    assert calls["tool"] == 4


def test_worker_running_job_poll_suspends_gracefully(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    """根因 B：作业 running → 有界轮询后优雅交还话筒，不烧猫粮不误报「空转」。"""
    from core.modules.agent.core.infra.memory import session_store as store
    from core.modules.agent.core.infra.memory.task_memory import get_task
    from core.modules.agent.core.policy.conf import WORKER_RUNNING_POLL_LIMIT

    monkeypatch.setattr(store, "sessions_root", lambda: tmp_path / "sessions")
    sid = "t_running_poll"
    calls = {"ask": 0, "tool": 0}

    def fake_ask(_messages, **_kwargs):
        calls["ask"] += 1
        return (
            '{"tool":"read_report","arguments":'
            '{"kind":"execution","key":"draft/t","layers":["enum","price"]}}'
        )

    def fake_use_tool(_catalog, name, arguments):
        calls["tool"] += 1
        return {
            "ok": True,
            "kind": "execution",
            "status": "running",
            "key": arguments.get("key"),
        }

    monkeypatch.setattr(worker, "ask", fake_ask)
    monkeypatch.setattr(worker, "use_tool", fake_use_tool)
    monkeypatch.setattr(
        worker, "worker_system_prompt", lambda _catalog, **_kw: "sys"
    )

    out = worker.run(
        ToolCatalog(),
        "执行",
        memory=[],
        max_steps=20,
        session_id=sid,
        provider_id="deepseek",
        work_lane="strategy",
        work_kind="run.simulate",
        pending_intent="confirm",
    )
    # 优雅挂起话术，而非「连续多次调用…空转」误报
    assert "还在运行" in out["reply"]
    assert "执行" in out["reply"]
    assert "连续多次" not in out["reply"]
    # 轮询有界：LIMIT+1 次（首次 + 限内重打），不再无限紧循环
    assert calls["tool"] == WORKER_RUNNING_POLL_LIMIT + 1
    # 挂 pending：用户回「执行」可续；断点进 milestones（job_polling）
    task = get_task(sid)
    assert task is not None
    assert task.get("pending") == "awaiting_plan_confirm"
    milestones = [str(m) for m in (task.get("milestones") or [])]
    assert any(
        "job_polling" in m and "last_tool=read_report" in m for m in milestones
    )


def test_worker_guided_resumes_validated_without_llm_wander(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    """P2-lite：上轮 validate 过没开跑 → 本轮 harness 直接 start+read，不问 LLM。"""
    from core.modules.agent.core.infra.memory import session_store as store
    from core.modules.agent.core.infra.memory import task_memory as tm

    monkeypatch.setattr(store, "sessions_root", lambda: tmp_path / "sessions")
    sid = "t_guided_resume"
    tm.ensure_worker_task(sid, goal="跑回测", kind="strategy.investigate")
    tm.patch_task(
        sid,
        stage="validated",
        binding_updates={"strategy_key": "draft/t", "job": "price_factor"},
        pending="",
    )
    calls = {"ask": 0, "tool": 0, "tools_before_first_ask": -1, "start_args": {}}

    def fake_ask(_messages, **_kwargs):
        if calls["tools_before_first_ask"] < 0:
            calls["tools_before_first_ask"] = calls["tool"]
        calls["ask"] += 1
        return '{"action":"deliver","reply":"机会数 3，收益 8%。"}'

    def fake_use_tool(_catalog, name, arguments):
        calls["tool"] += 1
        if name == "start_strategy_job":
            calls["start_args"] = dict(arguments)
            return {"ok": True, "status": "running", "job": "price_factor", "job_id": "j1"}
        if name == "read_report":
            return {
                "ok": True,
                "kind": "execution",
                "status": "completed",
                "summary": {"total_opportunities": 3},
                "layers": {
                    "enum": {"ok": True, "summary": {"total_opportunities": 3}}
                },
            }
        return {"ok": True, "tool": name, "action": arguments.get("action")}

    monkeypatch.setattr(worker, "ask", fake_ask)
    monkeypatch.setattr(worker, "use_tool", fake_use_tool)
    monkeypatch.setattr(
        worker, "worker_system_prompt", lambda _catalog, **_kw: "sys"
    )

    out = worker.run(
        ToolCatalog(),
        "执行",
        memory=[],
        max_steps=20,
        session_id=sid,
        provider_id="deepseek",
        work_lane="strategy",
        work_kind="investigate",
        pending_intent="confirm",
    )
    # start + read 都由 harness 在首次 ask 之前完成；LLM 只做一次叙述
    assert calls["tools_before_first_ask"] == 2
    assert calls["ask"] == 1
    tools = [str(t.get("tool") or t.get("name") or "") for t in out["tools_seen"]]
    assert tools == ["start_strategy_job", "read_report"]
    assert calls["start_args"].get("ignore_cache") is True
    assert calls["start_args"].get("job") == "price_factor"
    assert out["reply"] == "机会数 3，收益 8%。"


def test_worker_guided_fresh_run_auto_creates_first(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    """P2-lite：fresh 确认流 → 缺目录 create 由 harness 先做，再进 LLM 写作。"""
    from core.modules.agent.core.infra.memory import session_store as store
    from core.modules.agent.core.infra.memory import task_memory as tm

    monkeypatch.setattr(store, "sessions_root", lambda: tmp_path / "sessions")
    sid = "t_guided_fresh"
    tm.ensure_worker_task(sid, goal="写并跑", kind="strategy.investigate")
    tm.patch_task(
        sid,
        binding_updates={"strategy_key": "draft/guided_fresh_xyz", "job": "price_factor"},
        pending="",
    )
    calls = {"ask": 0, "tool": 0, "tools_before_first_ask": -1, "order": []}
    model_seq = [
        '{"tool":"strategy_ops","arguments":{"action":"write","key":"draft/guided_fresh_xyz","strategy_py":"x","settings_py":"y"}}',
        '{"tool":"strategy_ops","arguments":{"action":"validate","key":"draft/guided_fresh_xyz"}}',
        '{"tool":"start_strategy_job","arguments":{"job":"price_factor","key":"draft/guided_fresh_xyz","ignore_cache":true}}',
        '{"action":"deliver","reply":"机会数 5，跑完了。"}',
    ]

    def fake_ask(_messages, **_kwargs):
        if calls["tools_before_first_ask"] < 0:
            calls["tools_before_first_ask"] = calls["tool"]
        i = calls["ask"]
        calls["ask"] += 1
        return model_seq[min(i, len(model_seq) - 1)]

    def fake_use_tool(_catalog, name, arguments):
        calls["tool"] += 1
        action = str(arguments.get("action") or "")
        calls["order"].append((name, action))
        if name == "read_report":
            return {
                "ok": True,
                "kind": "execution",
                "status": "completed",
                "summary": {"total_opportunities": 5},
                "layers": {
                    "enum": {"ok": True, "summary": {"total_opportunities": 5}}
                },
            }
        if name == "start_strategy_job":
            return {"ok": True, "status": "running", "job": "price_factor", "job_id": "j1"}
        return {"ok": True, "tool": name, "action": action, "key": arguments.get("key")}

    monkeypatch.setattr(worker, "ask", fake_ask)
    monkeypatch.setattr(worker, "use_tool", fake_use_tool)
    monkeypatch.setattr(
        worker, "worker_system_prompt", lambda _catalog, **_kw: "sys"
    )

    out = worker.run(
        ToolCatalog(),
        "执行",
        memory=[],
        max_steps=30,
        session_id=sid,
        provider_id="deepseek",
        work_lane="strategy",
        work_kind="investigate",
        pending_intent="confirm",
    )
    # create 在首次 ask 前由 harness 完成
    assert calls["tools_before_first_ask"] == 1
    assert calls["order"][0] == ("strategy_ops", "create")
    # start 之后的 read_report 也由 harness 接管（模型序列里没有 read）
    assert ("read_report", "") in calls["order"]
    assert out["reply"] == "机会数 5，跑完了。"


def test_worker_guided_auto_start_fails_once_then_heal(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    """P2-lite：auto start 失败只打一次，随即交回模型走 how-to heal，不自动重试。"""
    from core.modules.agent.core.infra.memory import session_store as store
    from core.modules.agent.core.infra.memory import task_memory as tm

    monkeypatch.setattr(store, "sessions_root", lambda: tmp_path / "sessions")
    sid = "t_guided_start_fail"
    tm.ensure_worker_task(sid, goal="跑回测", kind="strategy.investigate")
    tm.patch_task(
        sid,
        stage="validated",
        binding_updates={"strategy_key": "draft/t", "job": "price_factor"},
        pending="",
    )
    calls = {"ask": 0, "start": 0, "saw_inject": 0}
    model_seq = [
        '{"tool":"strategy_ops","arguments":{"action":"write","key":"draft/t","strategy_py":"fixed","settings_py":"fixed"}}',
        '{"action":"deliver","reply":"已按说明书修复，请再执行。"}',
    ]

    def fake_ask(messages, **_kwargs):
        blob = "\n".join(str(m.get("content") or "") for m in messages)
        if "注入说明书" in blob or "系统已注入" in blob:
            calls["saw_inject"] += 1
        i = calls["ask"]
        calls["ask"] += 1
        return model_seq[min(i, len(model_seq) - 1)]

    def fake_use_tool(_catalog, name, arguments):
        if name == "start_strategy_job":
            calls["start"] += 1
            return {"ok": False, "status": "failed", "error": "hooks 未通过"}
        if name == "strategy_ops":
            return {"ok": True, "tool": name, "action": arguments.get("action"), "key": arguments.get("key")}
        return {"ok": True, "tool": name}

    monkeypatch.setattr(worker, "ask", fake_ask)
    monkeypatch.setattr(worker, "use_tool", fake_use_tool)
    monkeypatch.setattr(
        worker, "worker_system_prompt", lambda _catalog, **_kw: "sys"
    )
    monkeypatch.setattr(
        worker,
        "resolve_and_load",
        lambda hint, **_kw: (
            __import__(
                "core.modules.agent.core.intents.work.doc_catalog",
                fromlist=["card_by_id"],
            ).card_by_id("settings"),
            "# settings card\nsimulation.execution.mode",
        ),
    )

    out = worker.run(
        ToolCatalog(),
        "执行",
        memory=[],
        max_steps=20,
        session_id=sid,
        provider_id="deepseek",
        work_lane="strategy",
        work_kind="investigate",
        pending_intent="confirm",
    )
    # auto start 只打一次；失败 → how-to 注入 → 模型接手修复
    assert calls["start"] == 1
    assert calls["saw_inject"] >= 1
    assert "已按说明书修复" in out["reply"]


def test_worker_allows_strategy_ops_action_pipeline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """create→write→validate→start→read_report 不得被同名连击闸误杀。"""
    calls = {"ask": 0}
    seq = [
        '{"tool":"strategy_ops","arguments":{"action":"create","key":"draft/t"}}',
        '{"tool":"strategy_ops","arguments":{"action":"write","key":"draft/t","strategy_py":"x","settings_py":"y"}}',
        '{"tool":"strategy_ops","arguments":{"action":"validate","key":"draft/t"}}',
        '{"tool":"start_strategy_job","arguments":{"job":"price_factor","key":"draft/t","ignore_cache":true}}',
        '{"tool":"read_report","arguments":{"kind":"execution","key":"draft/t","layers":["enum","price"]}}',
        '{"reply":"机会数 3，已跑完"}',
    ]

    def fake_ask(messages, **_kwargs):
        i = calls["ask"]
        calls["ask"] += 1
        return seq[min(i, len(seq) - 1)]

    def fake_use_tool(_catalog, name, arguments):
        if name == "read_report":
            return {
                "ok": True,
                "kind": "execution",
                "status": "completed",
                "layers": {
                    "enum": {"ok": True, "summary": {"total_opportunities": 3}}
                },
            }
        return {"ok": True, "tool": name, "action": arguments.get("action"), "job_id": "j1"}

    monkeypatch.setattr(worker, "ask", fake_ask)
    monkeypatch.setattr(worker, "use_tool", fake_use_tool)
    monkeypatch.setattr(
        worker, "worker_system_prompt", lambda _catalog, **_kw: "sys"
    )

    out = worker.run(
        ToolCatalog(),
        "执行",
        memory=[],
        max_steps=20,
        session_id="t_ops_pipe",
        provider_id="deepseek",
        work_lane="strategy",
        work_kind="investigate",
        pending_intent="confirm",
    )
    assert out["reply"] == "机会数 3，已跑完"
    tools = [str(t.get("tool") or t.get("name") or "") for t in out["tools_seen"]]
    assert tools == [
        "strategy_ops",
        "strategy_ops",
        "strategy_ops",
        "start_strategy_job",
        "read_report",
    ]


def test_worker_blocks_reply_until_read_report_after_start(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """start 后直接 reply 必须被闸住，先读报告。"""
    calls = {"ask": 0}

    def fake_ask(messages, **_kwargs):
        blob = "\n".join(str(m.get("content") or "") for m in messages)
        i = calls["ask"]
        calls["ask"] += 1
        if i == 0:
            return (
                '{"tool":"start_strategy_job","arguments":'
                '{"job":"price_factor","key":"draft/t","ignore_cache":true}}'
            )
        if "read_report" in blob or "本地已有" in blob or "read_report_now" in blob:
            if i == 1:
                # 模型仍试图直接说话 → 应被闸
                return '{"reply":"已经开跑了"}'
            if i == 2:
                return (
                    '{"tool":"read_report","arguments":'
                    '{"kind":"execution","key":"draft/t","layers":["enum","price"]}}'
                )
            return '{"reply":"机会数 0，流水线已完成"}'
        return '{"reply":"已经开跑了"}'

    def fake_use_tool(_catalog, name, arguments):
        if name == "start_strategy_job":
            return {"ok": True, "status": "running", "job": "price_factor", "job_id": "j1"}
        if name == "read_report":
            return {
                "ok": True,
                "kind": "execution",
                "status": "completed",
                "layers": {
                    "enum": {"ok": True, "summary": {"total_opportunities": 0}}
                },
            }
        return {"ok": True, "tool": name}

    monkeypatch.setattr(worker, "ask", fake_ask)
    monkeypatch.setattr(worker, "use_tool", fake_use_tool)
    monkeypatch.setattr(
        worker, "worker_system_prompt", lambda _catalog, **_kw: "sys"
    )

    out = worker.run(
        ToolCatalog(),
        "执行",
        memory=[],
        max_steps=20,
        session_id="t_ops_must_read",
        provider_id="deepseek",
        work_lane="strategy",
        work_kind="investigate",
        pending_intent="confirm",
    )
    assert "机会数" in out["reply"]
    tools = [str(t.get("tool") or t.get("name") or "") for t in out["tools_seen"]]
    assert "start_strategy_job" in tools
    assert "read_report" in tools


def test_worker_validate_fail_injects_howto_then_rewrite(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """validate 失败 → 短目录选卡注入 → 立刻允许 write/validate/start。"""
    calls = {"ask": 0, "tools": [], "saw_inject": 0}

    def fake_ask(messages, **_kwargs):
        blob = "\n".join(str(m.get("content") or "") for m in messages)
        if "注入说明书" in blob or "系统已按短目录选中" in blob:
            calls["saw_inject"] += 1
        i = calls["ask"]
        calls["ask"] += 1
        seq = [
            '{"tool":"strategy_ops","arguments":{"action":"validate","key":"draft/t"}}',
            '{"tool":"strategy_ops","arguments":{"action":"write","key":"draft/t","strategy_py":"fixed","settings_py":"fixed"}}',
            '{"tool":"strategy_ops","arguments":{"action":"validate","key":"draft/t"}}',
            '{"tool":"start_strategy_job","arguments":{"job":"price_factor","key":"draft/t","ignore_cache":true}}',
            '{"tool":"read_report","arguments":{"kind":"execution","key":"draft/t","layers":["enum","price"]}}',
            '{"reply":"机会数 2，ok"}',
        ]
        return seq[min(i, len(seq) - 1)]

    def fake_use_tool(_catalog, name, arguments):
        action = str(arguments.get("action") or "")
        calls["tools"].append((name, action))
        if name == "strategy_ops" and action == "validate":
            if calls["tools"].count(("strategy_ops", "write")) == 0:
                return {
                    "ok": False,
                    "action": "validate",
                    "errors": ["settings 缺少 simulation（须为 dict）"],
                }
            return {"ok": True, "action": "validate"}
        if name == "read_report":
            return {
                "ok": True,
                "kind": "execution",
                "status": "completed",
                "layers": {
                    "enum": {"ok": True, "summary": {"total_opportunities": 2}}
                },
            }
        return {"ok": True, "tool": name, "action": action, "job_id": "j1"}

    monkeypatch.setattr(worker, "ask", fake_ask)
    monkeypatch.setattr(worker, "use_tool", fake_use_tool)
    monkeypatch.setattr(
        worker, "worker_system_prompt", lambda _catalog, **_kw: "sys"
    )
    # 避免测试打真 LLM：固定启发式选 settings
    monkeypatch.setattr(
        worker,
        "resolve_and_load",
        lambda hint, **_kw: (
            __import__(
                "core.modules.agent.core.intents.work.doc_catalog",
                fromlist=["card_by_id"],
            ).card_by_id("settings"),
            "# settings card\nsimulation.execution.mode",
        ),
    )

    out = worker.run(
        ToolCatalog(),
        "执行",
        memory=[],
        max_steps=20,
        session_id="t_ops_heal",
        provider_id="deepseek",
        work_lane="strategy",
        work_kind="investigate",
        pending_intent="confirm",
    )
    assert "机会数" in out["reply"]
    assert calls["saw_inject"] >= 1
    assert calls["tools"].count(("strategy_ops", "write")) == 1
    assert ("start_strategy_job", "") in calls["tools"]
    assert ("read_report", "") in calls["tools"]



def test_worker_local_gate_skips_create_when_dir_exists(
    tmp_path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """本地闸：目录已在时 create 不落盘；已有结果则先读报告。"""
    import json

    userspace = tmp_path / "userspace"
    strategies = userspace / "strategies"
    extension = userspace / "extension"
    folder = strategies / "draft_20261210_1312"
    folder.mkdir(parents=True)
    extension.mkdir(parents=True)
    (folder / "settings.py").write_text("settings = {}\n", encoding="utf-8")
    sims = folder / "results" / "simulations"
    sims.mkdir(parents=True)
    (sims / "meta.json").write_text(
        json.dumps({"registry": {"3": {"steps": {"enum": "ok"}}}}),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.path.get_userspace_root",
        lambda: userspace,
    )
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.path.get_strategies_root",
        lambda: strategies,
    )
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.path.get_extension_root",
        lambda: extension,
    )
    calls = {"ask": 0, "use": 0, "saw_gate": 0}

    def fake_ask(messages, **_kwargs):
        blob = "\n".join(str(m.get("content") or "") for m in messages)
        if "本地闸" in blob or "本地状态" in blob or "本地结果" in blob:
            calls["saw_gate"] += 1
        i = calls["ask"]
        calls["ask"] += 1
        # draft_1312 本地已有 simulation → 开场催 read_report
        if "read_report" in blob or "本地结果" in blob:
            if '"tool":"read_report"' not in blob and i < 2:
                return (
                    '{"tool":"read_report","arguments":{"kind":"execution",'
                    '"key":"draft_20261210_1312","layers":["enum","price"]}}'
                )
        seq = [
            '{"tool":"read_report","arguments":{"kind":"execution","key":"draft_20261210_1312","layers":["enum","price"]}}',
            '{"reply":"机会数 0，本地 v3 已读"}',
        ]
        return seq[min(i, len(seq) - 1)]

    def fake_use_tool(_catalog, name, arguments):
        calls["use"] += 1
        action = str((arguments or {}).get("action") or "")
        assert not (name == "strategy_ops" and action == "create")
        if name == "read_report":
            return {
                "ok": True,
                "kind": "execution",
                "status": "completed",
                "layers": {
                    "enum": {"ok": True, "summary": {"total_opportunities": 0}}
                },
            }
        return {"ok": True, "tool": name, "action": action, "job_id": "j1"}

    monkeypatch.setattr(worker, "ask", fake_ask)
    monkeypatch.setattr(worker, "use_tool", fake_use_tool)
    monkeypatch.setattr(
        worker, "worker_system_prompt", lambda _catalog, **_kw: "sys"
    )

    from core.modules.agent.core.infra.memory import task_memory as tm

    sid = "t_ops_local_gate"
    tm.ensure_worker_task(sid, goal="测本地闸", kind="strategy.author")
    tm.patch_task(
        sid,
        binding_updates={"strategy_key": "draft_20261210_1312", "job": "price_factor"},
        pending="",
    )

    out = worker.run(
        ToolCatalog(),
        "执行",
        memory=[],
        max_steps=20,
        session_id=sid,
        provider_id="deepseek",
        work_lane="strategy",
        work_kind="investigate",
        pending_intent="confirm",
    )
    assert "机会数" in out["reply"]
    assert calls["saw_gate"] >= 1
    assert calls["use"] >= 1
    tools = [str(t.get("tool") or t.get("name") or "") for t in out["tools_seen"]]
    assert "read_report" in tools


def test_worker_create_already_done_nudges_write(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """目录已在：create 幂等后必须催 write，不能当失败空转。"""
    calls = {"ask": 0, "saw_nudge": 0}

    def fake_ask(messages, **_kwargs):
        blob = "\n".join(str(m.get("content") or "") for m in messages)
        if "禁止再调 create" in blob or "目录已存在" in blob:
            calls["saw_nudge"] += 1
        i = calls["ask"]
        calls["ask"] += 1
        seq = [
            '{"tool":"strategy_ops","arguments":{"action":"create","key":"draft/t"}}',
            '{"tool":"strategy_ops","arguments":{"action":"write","key":"draft/t","strategy_py":"x","settings_py":"y"}}',
            '{"tool":"strategy_ops","arguments":{"action":"validate","key":"draft/t"}}',
            '{"tool":"start_strategy_job","arguments":{"job":"price_factor","key":"draft/t","ignore_cache":true}}',
            '{"tool":"read_report","arguments":{"kind":"execution","key":"draft/t","layers":["enum","price"]}}',
            '{"reply":"机会数 1，开跑了"}',
        ]
        return seq[min(i, len(seq) - 1)]

    def fake_use_tool(_catalog, name, arguments):
        action = str((arguments or {}).get("action") or "")
        if name == "strategy_ops" and action == "create":
            return {
                "ok": True,
                "already_done": True,
                "action": "create",
                "key": "draft/t",
                "note": "目录已存在",
            }
        if name == "read_report":
            return {
                "ok": True,
                "kind": "execution",
                "status": "completed",
                "layers": {
                    "enum": {"ok": True, "summary": {"total_opportunities": 1}}
                },
            }
        return {"ok": True, "tool": name, "action": action, "job_id": "j1"}

    monkeypatch.setattr(worker, "ask", fake_ask)
    monkeypatch.setattr(worker, "use_tool", fake_use_tool)
    monkeypatch.setattr(
        worker, "worker_system_prompt", lambda _catalog, **_kw: "sys"
    )

    out = worker.run(
        ToolCatalog(),
        "执行",
        memory=[],
        max_steps=20,
        session_id="t_ops_exists",
        provider_id="deepseek",
        work_lane="strategy",
        work_kind="investigate",
        pending_intent="confirm",
    )
    assert "开跑了" in out["reply"] or "机会数" in out["reply"]
    assert calls["saw_nudge"] >= 1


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


def test_worker_stall_records_stage_breakpoint(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    """空转停住：stage 已落 task、断点（stage+last_tool）进 milestones，pending 保留可续。"""
    from core.modules.agent.core.infra.memory import session_store as store
    from core.modules.agent.core.infra.memory.task_memory import get_task

    monkeypatch.setattr(store, "sessions_root", lambda: tmp_path / "sessions")
    sid = "t_stall_stage"

    def fake_ask(_messages, **_kwargs):
        return '{"tool":"strategy_ops","arguments":{"action":"create","key":"draft/s"}}'

    def fake_use_tool(_catalog, name, arguments):
        return {
            "ok": True,
            "tool": name,
            "action": "create",
            "key": arguments.get("key"),
        }

    monkeypatch.setattr(worker, "ask", fake_ask)
    monkeypatch.setattr(worker, "use_tool", fake_use_tool)
    monkeypatch.setattr(
        worker, "worker_system_prompt", lambda _catalog, **_kw: "sys"
    )

    out = worker.run(
        ToolCatalog(),
        "执行",
        memory=[],
        max_steps=20,
        session_id=sid,
        provider_id="deepseek",
        work_lane="strategy",
        work_kind="author",
        pending_intent="confirm",
    )
    assert "连续多次" in out["reply"]
    task = get_task(sid)
    assert task is not None
    # create 成功过一次 → stage 已持久化；停住不清空
    assert task.get("stage") == "created"
    assert task.get("pending") == "awaiting_plan_confirm"
    milestones = [str(m) for m in (task.get("milestones") or [])]
    assert any(
        "stall" in m and "last_tool=strategy_ops" in m for m in milestones
    )


def test_worker_structured_plan_stores_object(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    """P1 协议：action=propose_plan + plan 对象 → 落 task.plan + digest + pending。"""
    from core.modules.agent.core.infra.memory import session_store as store
    from core.modules.agent.core.infra.memory.task_memory import get_task

    monkeypatch.setattr(store, "sessions_root", lambda: tmp_path / "sessions")
    one = "科技股中收盘价站上 20 日均线且当日成交额高于近 20 日均额，按默认止盈止损验证"
    payload = (
        '{"action":"propose_plan","plan":{"kind":"test","one_liner":"%s",'
        '"pool":"科技股","entry":"站上20日均线","exits":"止损10%%/止盈20%%",'
        '"key":"draft_t","defaults":["样本约300只"]},'
        '"reply":"## 测试计划\\n\\n一句话：%s\\n\\n**请回复「执行」开始。**"}'
    ) % (one, one)

    monkeypatch.setattr(worker, "ask", lambda _m, **_k: payload)
    monkeypatch.setattr(
        worker, "worker_system_prompt", lambda _catalog, **_kw: "sys"
    )

    sid = "t_struct_plan"
    out = worker.run(
        ToolCatalog(),
        "想一个科技股策略",
        memory=[],
        max_steps=5,
        session_id=sid,
        provider_id="deepseek",
        work_lane="strategy",
        work_kind="ideate",
    )
    assert "测试计划" in out["reply"]
    task = get_task(sid)
    assert task is not None
    assert task.get("pending") == "awaiting_plan_confirm"
    assert (task.get("plan") or {}).get("one_liner") == one
    assert (task.get("plan") or {}).get("pool") == "科技股"
    assert task.get("working_digest") == one


def test_worker_deliver_action_short_circuits(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    """action=deliver：显式交付直接收束，不再被许可嗅探正则拦下空转。"""
    from core.modules.agent.core.infra.memory import session_store as store

    monkeypatch.setattr(store, "sessions_root", lambda: tmp_path / "sessions")
    payload = '{"action":"deliver","reply":"要不要我改成60日均线再测？"}'
    monkeypatch.setattr(worker, "ask", lambda _m, **_k: payload)
    monkeypatch.setattr(
        worker, "worker_system_prompt", lambda _catalog, **_kw: "sys"
    )

    out = worker.run(
        ToolCatalog(),
        "执行",
        memory=[],
        max_steps=5,
        session_id="t_deliver",
        provider_id="deepseek",
        work_lane="strategy",
        work_kind="investigate",
        pending_intent="confirm",
    )
    assert out["reply"] == "要不要我改成60日均线再测？"


def test_reported_stage_edits_instead_of_rereading(
    monkeypatch: pytest.MonkeyPatch, tmp_path
) -> None:
    """报告已交付：用户要改条件时直接改文件，不再强制读报告重讲。"""
    from core.modules.agent.core.infra.memory import session_store as store
    from core.modules.agent.core.infra.memory import task_memory as tm
    import core.modules.agent.core.intents.work.strategy_presence as presence

    monkeypatch.setattr(store, "sessions_root", lambda: tmp_path / "sessions")
    sid = "t_reported_edit"
    tm.ensure_worker_task(sid, goal="回测", kind="strategy.investigate")
    tm.patch_task(
        sid, stage="reported", binding_updates={"strategy_key": "demo/ma"}
    )
    monkeypatch.setattr(
        presence, "resolve_strategy_presence", lambda key="", task=None: ("demo/ma", True)
    )
    monkeypatch.setattr(presence, "latest_simulation_version", lambda key: "3")
    calls = {"tools": [], "ask": 0, "saw_reread": False}

    def fake_ask(messages, **_kwargs):
        blob = "\n".join(str(m.get("content") or "") for m in messages)
        if "立刻 `read_report`" in blob or "read_report_now" in blob:
            calls["saw_reread"] = True
        calls["ask"] += 1
        if calls["ask"] == 1:
            return (
                '{"tool":"strategy_ops","arguments":'
                '{"action":"patch","key":"demo/ma","patch":{"hooks":"looser"}}}'
            )
        return '{"action":"deliver","reply":"已放宽条件，准备重跑"}'

    def fake_use_tool(_catalog, name, arguments):
        calls["tools"].append((name, str(arguments.get("action") or "")))
        return {"ok": True, "action": arguments.get("action"), "key": "demo/ma"}

    monkeypatch.setattr(worker, "ask", fake_ask)
    monkeypatch.setattr(worker, "use_tool", fake_use_tool)
    monkeypatch.setattr(
        worker, "worker_system_prompt", lambda _catalog, **_kw: "sys"
    )

    out = worker.run(
        ToolCatalog(),
        "可以适当放宽条件",
        memory=[],
        max_steps=6,
        session_id=sid,
        provider_id="deepseek",
        work_lane="strategy",
        work_kind="investigate",
        pending_intent="confirm",
    )
    assert calls["saw_reread"] is False
    assert calls["tools"][0] == ("strategy_ops", "patch")
    assert "read_report" not in {name for name, _action in calls["tools"]}
    assert out["reply"] == "已放宽条件，准备重跑"

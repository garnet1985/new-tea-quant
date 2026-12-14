"""work：一级分流 + 入口骨架（扫描借数据、编排确认等）。"""

from __future__ import annotations

import pytest

from core.modules.agent.core.intents.work.classify import (
    classify_branch,
    resolve_entry,
)
from core.modules.agent.core.intents.work.run import run
from core.modules.agent.core.nav.work import route

from core.modules.agent.evaluate.intent.work import CASES


@pytest.mark.parametrize("case", CASES)
def test_classify_and_route(case: dict):
    text, branch, entry = case["text"], case["branch"], case["entry"]
    assert classify_branch(text) == branch
    assert resolve_entry(text)[2] == entry
    assert route(text) == entry


def test_scan_without_strategy_lists_all(monkeypatch):
    monkeypatch.setattr(
        "core.modules.agent.core.intents.work.strategy_presence._strategy_infos",
        lambda: [
            {"key": "dual_ma", "display_name": "双均线金叉", "is_enabled": True},
            {"key": "low_price", "display_name": "低价股", "is_enabled": True},
        ],
    )
    monkeypatch.setattr(
        "core.modules.agent.core.intents.work.strategy_presence.bound_strategy_key",
        lambda _sid: "",
    )
    out = run("扫描当前机会", session_id="w1", extras={"deps_ready": False})
    assert out.status == "done"
    text = out.output or ""
    assert "dual_ma" in text and "low_price" in text
    assert "scan_exec" not in (out.short_patch.get("path") or [])


def _isolate_strategies(tmp_path, monkeypatch):
    root = tmp_path / "strategies"
    root.mkdir()
    template = tmp_path / "empty_strategy"
    template.mkdir()
    (template / "settings.py").write_text(
        "settings = {\n"
        '    "is_enabled": False,\n'
        '    "meta": {"key": "empty_strategy", "display_name": "空白",\n'
        '            "details": {"entry": ["待填写"]}},\n'
        '    "goal": {"stop_loss": {"stages": [{"ratio": -0.1, "close_invest": True}]}},\n'
        '    "portfolio": {"initial_capital": 1000000, "allocation": {"mode": "equal_capital"}},\n'
        "}\n",
        encoding="utf-8",
    )
    (template / "strategy.py").write_text("# template\n", encoding="utf-8")
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.path.get_strategies_root",
        lambda: root,
    )
    monkeypatch.setattr(
        "core.infra.project_context.ProjectContext.path.get_strategy_scaffold_template",
        lambda: template,
    )


def test_strategy_author_suspend_confirm(tmp_path, monkeypatch):
    from core.modules.agent.core.infra.memory import session_store as store

    monkeypatch.setattr(store, "sessions_root", lambda: tmp_path / "sessions")
    _isolate_strategies(tmp_path, monkeypatch)
    out = run(
        "帮我写一个均线策略并回测",
        session_id="w3",
        extras={"await_confirm": True},
    )
    assert out.status == "suspend"
    assert out.short_patch.get("blocked_confirm") is True
    assert "策略计划" in (out.output or "")


def test_strategy_author_defaults_to_plan(tmp_path, monkeypatch):
    from core.modules.agent.core.infra.memory import task_memory as tm
    from core.modules.agent.core.infra.memory import session_store as store

    monkeypatch.setattr(store, "sessions_root", lambda: tmp_path / "sessions")
    _isolate_strategies(tmp_path, monkeypatch)
    out = run("帮我写一个均线策略并回测", session_id="w3plan")
    assert out.status == "suspend"
    assert "策略计划" in (out.output or "")
    assert "draft_ma" in (out.output or "")
    task = tm.get_task("w3plan")
    assert task and task.get("pending") == "awaiting_plan_confirm"
    binding = task.get("binding") or {}
    assert binding.get("strategy_key")


def test_nav_trusts_model_over_utterance(monkeypatch):
    """入口以模型为准，不用口语句式正则改写。"""
    from core.modules.agent.core.intents.work import classify as clf

    monkeypatch.setattr(clf, "_resolve_entry_llm", lambda *a, **k: "work/strategy_improve")
    assert (
        clf.resolve_entry("可以适当放宽条件", provider_id="deepseek")[2]
        == "work/strategy_improve"
    )


def test_executed_strategy_revises_without_worker(tmp_path, monkeypatch):
    """stage 已交付：改条件走封闭链，不进 worker，也不新开计划。"""
    from core.modules.agent.core.infra.memory import session_store as store
    from core.modules.agent.core.infra.memory import task_memory as tm
    import core.modules.agent.core.intents.work.revise_chain as revise
    import core.modules.agent.core.intents.work.worker_loop as wl
    import core.modules.agent.core.tools.strategy.jobs as jobs
    import core.modules.agent.core.tools.strategy.ops as ops

    monkeypatch.setattr(store, "sessions_root", lambda: tmp_path / "sessions")
    sid = "w_loosen"
    tm.ensure_worker_task(sid, goal="回测", kind="strategy.investigate")
    tm.patch_task(
        sid,
        stage="reported",
        binding_updates={"strategy_key": "demo/ma", "job": "price_factor"},
    )
    actions = []

    def fake_worker(*_a, **_k):
        raise AssertionError("已执行策略不应进入开放 worker")

    def fake_ops(arguments):
        actions.append(str(arguments.get("action") or ""))
        return {"ok": True, "key": "demo/ma", "action": arguments.get("action")}

    def fake_start(arguments):
        actions.append(("start", arguments.get("job"), arguments.get("ignore_cache")))
        return {"ok": True, "status": "running", "job": arguments.get("job")}

    monkeypatch.setattr(wl, "run", fake_worker)
    monkeypatch.setattr(revise, "load_strategy_rules", lambda key: "settings core")
    monkeypatch.setattr(
        revise,
        "decide_revision",
        lambda **_k: {"patch": {"core": {"amount_ratio": 0.8}}},
    )
    monkeypatch.setattr(ops, "strategy_ops", fake_ops)
    monkeypatch.setattr(jobs, "start_strategy_job", fake_start)
    out = run(
        "OK，跑出来没有机会，是不是太严格，可以适当放宽条件",
        session_id=sid,
    )
    assert "重新开跑" in (out.output or "")
    assert "demo/ma" in (out.output or "")
    assert "测试计划" not in (out.output or "")
    assert "read_file" not in (out.output or "")
    assert actions[:2] == ["patch", "validate"]
    assert actions[2] == ("start", "price_factor", True)


def test_running_stage_does_not_revise(tmp_path, monkeypatch):
    """作业还在跑：不改文件，也不进 worker。"""
    from core.modules.agent.core.infra.memory import session_store as store
    from core.modules.agent.core.infra.memory import task_memory as tm
    import core.modules.agent.core.intents.work.revise_chain as revise
    import core.modules.agent.core.intents.work.worker_loop as wl

    monkeypatch.setattr(store, "sessions_root", lambda: tmp_path / "sessions")
    sid = "w_running"
    tm.ensure_worker_task(sid, goal="回测", kind="strategy.investigate")
    tm.patch_task(
        sid,
        stage="running",
        binding_updates={"strategy_key": "demo/ma", "job": "price_factor"},
    )

    def boom(*_a, **_k):
        raise AssertionError("running 不应改条件或进 worker")

    monkeypatch.setattr(wl, "run", boom)
    monkeypatch.setattr(revise, "run_revise", boom)
    out = run("可以适当放宽条件", session_id=sid)
    assert "还在跑" in (out.output or "")


def test_improve_uses_task_key_in_worker(tmp_path, monkeypatch):
    """改进作业：key 来自任务，交给 worker，不再空 key 直接 start。"""
    from core.modules.agent.core.infra.memory import session_store as store
    from core.modules.agent.core.infra.memory import task_memory as tm
    import core.modules.agent.core.intents.work.worker_loop as wl

    monkeypatch.setattr(store, "sessions_root", lambda: tmp_path / "sessions")
    sid = "w_attr"
    tm.ensure_worker_task(sid, goal="回测", kind="strategy.investigate")
    tm.patch_task(sid, binding_updates={"strategy_key": "demo/ma"})
    seen = {}

    def fake_worker(_catalog, text, **kwargs):
        seen["text"] = text
        seen["kind"] = kwargs.get("work_kind")
        return {"reply": "按这条改进", "tools_seen": []}

    monkeypatch.setattr(wl, "run", fake_worker)
    out = run("对这个策略做归因改进", session_id=sid)
    assert out.output == "按这条改进"
    assert "不能为空" not in (out.output or "")
    assert "demo/ma" in str(seen.get("text") or "")
    assert seen.get("kind") == "investigate"


def test_strategy_author_confirm_runs_worker(monkeypatch, tmp_path):
    from core.modules.agent.core.infra.memory import session_store as store
    from core.modules.agent.core.intents.work.confirm import begin_plan_confirm
    import core.modules.agent.core.intents.work.worker_loop as wl

    monkeypatch.setattr(store, "sessions_root", lambda: tmp_path / "sessions")
    begin_plan_confirm(
        "w3go",
        goal="均线",
        work_entry="work/strategy_author",
        strategy_key="demo/ma",
        job="price_factor",
    )
    seen = {}

    def fake_worker(catalog, text, **kwargs):
        seen["text"] = text
        seen["lane"] = kwargs.get("work_lane")
        seen["kind"] = kwargs.get("work_kind")
        seen["allow"] = set(kwargs.get("allowed_tool_names") or [])
        return {"reply": "worker-ok", "tools_seen": [{"tool": "strategy_ops"}]}

    monkeypatch.setattr(wl, "run", fake_worker)
    out = run(
        "执行",
        session_id="w3go",
        extras={"strategy_key": "demo/ma"},
        provider_id="deepseek",
    )
    assert out.status == "done"
    assert out.output == "worker-ok"
    assert seen.get("lane") == "strategy"
    assert seen.get("kind") == "investigate"
    assert "strategy_ops" in seen.get("allow", set())
    assert "demo/ma" in str(seen.get("text") or "")


def test_data_lookup_handoff_search():
    out = run(
        "本地有没有这份行情数据",
        session_id="w4",
        extras={"local_hit": False},
    )
    assert out.status == "handoff"
    assert out.handoff_intent == "search"


def test_post_orchestrate_requires_confirm():
    out = run("编排一个新后处理计划", session_id="w5")
    assert out.status == "suspend"
    assert out.short_patch.get("blocked_confirm") is True

    done = run(
        "编排一个新后处理计划",
        session_id="w5b",
        extras={"confirmed": True},
    )
    assert done.status == "done"


def test_tag_update_already_fresh():
    out = run(
        "更新一下标签定义",
        session_id="w6",
        extras={"need_update": False},
    )
    assert out.status == "done"
    assert out.short_patch.get("already_fresh") is True


def test_route_respects_pinned_entry():
    assert route("随便", short={"work_entry": "work/scan"}) == "work/scan"


def test_general_validate_invokes_strategy_ops(monkeypatch):
    from core.modules.agent.core.intents.work.chains import entry as mod
    from core.modules.agent.core.intents.work.chains.entry import WorkGeneralChain
    from core.modules.agent.core.infra.loop.types import StepContext

    calls = []

    def fake_invoke(step, catalog, name, arguments=None, *, short=None):
        calls.append((name, arguments))
        return {
            "ok": True,
            "denied": False,
            "name": name,
            "result": {"ok": True, "message": "校验通过"},
            "error": None,
        }

    monkeypatch.setattr(mod, "invoke_allowed", fake_invoke)
    out = WorkGeneralChain().run(
        StepContext(user_text="策略校验一下", session_id="wg1")
    )
    assert out.status == "done"
    assert calls and calls[0][0] == "strategy_ops"
    assert "校验通过" in (out.output or "")


def test_general_denies_write_probe(monkeypatch):
    from core.modules.agent.core.intents.work.chains import entry as mod
    from core.modules.agent.core.intents.work.chains.entry import WorkGeneralChain
    from core.modules.agent.core.infra.loop.types import StepContext

    denied = []

    def fake_invoke(step, catalog, name, arguments=None, *, short=None):
        if name == "write_file":
            denied.append(name)
            if short is not None:
                short.setdefault("visited", []).append(
                    {"tool": name, "ok": False, "denied": True}
                )
            return {
                "ok": False,
                "denied": True,
                "name": name,
                "result": None,
                "error": "tool_denied:write_file",
            }
        return {
            "ok": True,
            "denied": False,
            "name": name,
            "result": {"ok": True, "summaries": []},
            "error": None,
        }

    monkeypatch.setattr(mod, "invoke_allowed", fake_invoke)
    out = WorkGeneralChain().run(
        StepContext(
            user_text="列出策略",
            session_id="wg2",
            extras={"probe_deny_write": True},
        )
    )
    assert "write_file" in denied
    assert any(
        v.get("denied") for v in (out.short_patch.get("visited") or [])
    )


def test_data_lookup_lists_tables(monkeypatch):
    from core.modules.agent.core.intents.work.chains import entry as mod
    from core.modules.agent.core.intents.work.chains.entry import WorkDataLookupChain
    from core.modules.agent.core.infra.loop.types import StepContext

    def fake_invoke(step, catalog, name, arguments=None, *, short=None):
        if name == "list_data_tables":
            return {
                "ok": True,
                "denied": False,
                "name": name,
                "result": {"ok": True, "tables": [{"name": "kline_daily"}]},
                "error": None,
            }
        return {
            "ok": True,
            "denied": False,
            "name": name,
            "result": {"ok": True, "sources": []},
            "error": None,
        }

    monkeypatch.setattr(mod, "invoke_allowed", fake_invoke)
    out = WorkDataLookupChain().run(
        StepContext(
            user_text="本机有没有沪深日线",
            session_id="wd1",
            extras={"local_hit": True},
        )
    )
    assert out.status == "done"
    assert "kline_daily" in (out.output or "")


def test_scan_exec_without_key_asks_instead_of_starting(monkeypatch):
    from core.modules.agent.core.intents.work.chains import entry as mod
    from core.modules.agent.core.intents.work.chains.entry import WorkScanExecChain
    from core.modules.agent.core.infra.loop.types import StepContext

    def fail_invoke(*_a, **_k):
        raise AssertionError("empty key must not start a scan")

    monkeypatch.setattr(mod, "invoke_allowed", fail_invoke)
    monkeypatch.setattr(
        "core.modules.agent.core.intents.work.strategy_presence.bound_strategy_key",
        lambda _sid: "",
    )
    monkeypatch.setattr(
        "core.modules.agent.core.intents.work.strategy_presence._strategy_infos",
        lambda: [
            {"key": "ma_cross", "unique_relative_path": "demo/ma_cross", "display_name": "均线", "is_enabled": True},
            {"key": "rsi_v1", "unique_relative_path": "demo/rsi_v1", "display_name": "RSI", "is_enabled": True},
        ],
    )
    out = WorkScanExecChain().run(
        StepContext(user_text="扫描当前机会", session_id="ws0")
    )
    assert out.status == "done"
    assert "策略" in (out.output or "")
    assert "key 不能为空" not in (out.output or "")


def test_scan_strict_stale_refuses_without_updating(monkeypatch):
    from core.modules.agent.core.intents.work.chains.entry import WorkScanChain
    from core.modules.agent.core.infra.loop.types import StepContext

    monkeypatch.setattr(
        "core.modules.agent.core.intents.work.strategy_presence.scan_choice",
        lambda: (False, "数据不是最新"),
    )
    out = WorkScanChain().run(
        StepContext(
            user_text="扫描",
            session_id="ws-strict",
            extras={"strategy_key": "dual_ma"},
        )
    )
    assert out.status == "done"
    assert out.next is None
    assert "数据不是最新" in (out.output or "")


def test_scan_wording_without_key_lists_catalog(monkeypatch):
    from core.modules.agent.core.intents.work.chains import entry as mod
    from core.modules.agent.core.intents.work.chains.entry import WorkScanExecChain
    from core.modules.agent.core.infra.loop.types import StepContext

    def fail_invoke(*_a, **_k):
        raise AssertionError("unknown strategy must not start a scan")

    monkeypatch.setattr(mod, "invoke_allowed", fail_invoke)
    monkeypatch.setattr(
        "core.modules.agent.core.intents.work.strategy_presence.bound_strategy_key",
        lambda _sid: "",
    )
    monkeypatch.setattr(
        "core.modules.agent.core.intents.work.strategy_presence._strategy_infos",
        lambda: [
            {"key": "dual_ma", "display_name": "双均线金叉", "is_enabled": True},
            {"key": "ma_cross_10_30", "display_name": "双均线金叉策略", "is_enabled": True},
        ],
    )
    out = WorkScanExecChain().run(
        StepContext(
            user_text="帮我扫描一下当前市场里符合均线金叉的机会",
            session_id="ws-gold",
        )
    )
    text = out.output or ""
    assert out.status == "done"
    assert "dual_ma" in text and "ma_cross_10_30" in text
    assert "请从本机策略里选" in text


def test_scan_exec_reply_names_the_key(monkeypatch):
    from core.modules.agent.core.intents.work.chains import entry as mod
    from core.modules.agent.core.intents.work.chains.entry import WorkScanExecChain
    from core.modules.agent.core.infra.loop.types import StepContext

    calls = []

    def fake_invoke(step, catalog, name, arguments=None, *, short=None):
        calls.append((name, arguments))
        return {
            "ok": True,
            "denied": False,
            "name": name,
            "result": {"ok": True, "message": "扫描已排队"},
            "error": None,
        }

    monkeypatch.setattr(mod, "invoke_allowed", fake_invoke)
    monkeypatch.setattr(
        "core.modules.agent.core.intents.work.strategy_presence.scan_choice",
        lambda: (True, ""),
    )
    monkeypatch.setattr(
        "core.modules.agent.core.intents.work.strategy_presence.scan_refusal",
        lambda _demo: "",
    )
    monkeypatch.setattr(
        "core.modules.agent.core.intents.work.strategy_presence._strategy_infos",
        lambda: [
            {"key": "dual_ma", "display_name": "双均线金叉", "is_enabled": True},
            {"key": "ma_cross_10_30", "display_name": "双均线金叉策略", "is_enabled": True},
            {"key": "low_price", "display_name": "低价股", "is_enabled": True},
        ],
    )
    out = WorkScanExecChain().run(
        StepContext(user_text="dual_ma", session_id="ws-pick")
    )
    assert out.status == "done"
    assert calls and calls[0][1].get("key") == "dual_ma"
    assert calls[0][1].get("job") == "scan"
    assert "需要指定策略" not in (out.output or "")


def test_scan_exec_key_token_is_identifier_gate(monkeypatch):
    from core.modules.agent.core.intents.work.chains import entry as mod
    from core.modules.agent.core.intents.work.chains.entry import WorkScanExecChain
    from core.modules.agent.core.infra.loop.types import StepContext

    calls = []

    def fake_invoke(step, catalog, name, arguments=None, *, short=None):
        calls.append(arguments)
        return {
            "ok": True,
            "denied": False,
            "name": name,
            "result": {"ok": True, "message": "扫描已排队"},
            "error": None,
        }

    monkeypatch.setattr(mod, "invoke_allowed", fake_invoke)
    monkeypatch.setattr(
        "core.modules.agent.core.intents.work.strategy_presence.scan_choice",
        lambda: (True, ""),
    )
    monkeypatch.setattr(
        "core.modules.agent.core.intents.work.strategy_presence.scan_refusal",
        lambda _demo: "",
    )
    monkeypatch.setattr(
        "core.modules.agent.core.intents.work.strategy_presence._strategy_infos",
        lambda: [
            {"key": "dual_ma", "display_name": "双均线金叉", "is_enabled": True},
            {"key": "ma_cross_10_30", "display_name": "双均线金叉策略", "is_enabled": True},
        ],
    )
    out = WorkScanExecChain().run(
        StepContext(user_text="用 dual_ma 扫", session_id="ws-token")
    )
    assert out.status == "done"
    assert calls and calls[0].get("key") == "dual_ma"


def test_scan_exec_starts_job(monkeypatch):
    from core.modules.agent.core.intents.work.chains import entry as mod
    from core.modules.agent.core.intents.work.chains.entry import WorkScanExecChain
    from core.modules.agent.core.infra.loop.types import StepContext

    calls = []

    def fake_invoke(step, catalog, name, arguments=None, *, short=None):
        calls.append((name, arguments))
        return {
            "ok": True,
            "denied": False,
            "name": name,
            "result": {"ok": True, "job_id": "scan-9", "message": "扫描已排队"},
            "error": None,
        }

    monkeypatch.setattr(mod, "invoke_allowed", fake_invoke)
    monkeypatch.setattr(
        "core.modules.agent.core.intents.work.strategy_presence.scan_refusal",
        lambda _demo: "",
    )
    monkeypatch.setattr(
        "core.modules.agent.core.intents.work.strategy_presence.scan_choice",
        lambda: (True, ""),
    )
    out = WorkScanExecChain().run(
        StepContext(
            user_text="扫描当前机会",
            session_id="ws1",
            extras={"strategy_key": "demo/ma"},
        )
    )
    assert out.status == "done"
    assert calls and calls[0][0] == "start_strategy_job"
    assert calls[0][1].get("job") == "scan"
    assert "scan-9" in (out.output or "") or "排队" in (out.output or "")


def test_tag_create_confirm_runs_worker(monkeypatch, tmp_path):
    from core.modules.agent.core.infra.memory import session_store as store
    from core.modules.agent.core.intents.work.chains.entry import WorkTagCreateChain
    from core.modules.agent.core.infra.loop.types import StepContext
    import core.modules.agent.core.intents.work.worker_loop as wl

    monkeypatch.setattr(store, "sessions_root", lambda: tmp_path / "sessions")
    seen = {}

    def fake_worker(catalog, text, **kwargs):
        seen["lane"] = kwargs.get("work_lane")
        seen["kind"] = kwargs.get("work_kind")
        seen["text"] = text
        return {"reply": "tag-worker-ok", "tools_seen": [{"tool": "tag_ops"}]}

    monkeypatch.setattr(wl, "run", fake_worker)
    out = WorkTagCreateChain().run(
        StepContext(
            user_text="新建一个标签",
            session_id="wt1",
            provider_id="deepseek",
            extras={
                "tag_key": "demo_tag",
                "confirmed": True,
                "skip_confirm": True,
            },
        )
    )
    assert out.status == "done"
    assert out.output == "tag-worker-ok"
    assert seen.get("lane") == "tag"
    assert seen.get("kind") == "author"
    assert "demo_tag" in str(seen.get("text") or "")


def test_data_renew_starts_when_needed(monkeypatch):
    from core.modules.agent.core.intents.work.chains import entry as mod
    from core.modules.agent.core.intents.work.chains.entry import WorkDataRenewChain
    from core.modules.agent.core.infra.loop.types import StepContext

    calls = []

    def fake_invoke(step, catalog, name, arguments=None, *, short=None):
        calls.append(name)
        if name == "check_data_freshness":
            return {
                "ok": True,
                "denied": False,
                "name": name,
                "result": {"ok": True, "stale": True},
                "error": None,
            }
        if name == "start_data_renew":
            return {
                "ok": True,
                "denied": False,
                "name": name,
                "result": {"ok": True, "job_id": "renew-1"},
                "error": None,
            }
        return {
            "ok": True,
            "denied": False,
            "name": name,
            "result": {"ok": True},
            "error": None,
        }

    monkeypatch.setattr(mod, "invoke_allowed", fake_invoke)
    out = WorkDataRenewChain().run(
        StepContext(
            user_text="帮我更新下数据",
            session_id="wr1",
            extras={"need_update": True},
        )
    )
    assert "start_data_renew" in calls
    assert out.status == "done"
    assert "renew-1" in (out.output or "")

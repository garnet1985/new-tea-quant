"""explain：四支路 + call search 兜底。"""

from __future__ import annotations

import pytest
from typing import ClassVar

from core.modules.agent.core.intents.explain.classify import (
    BRANCH_CODE,
    BRANCH_CONCEPT,
    BRANCH_EXTERNAL,
    BRANCH_REPORT,
    classify_branch,
)
from core.modules.agent.core.intents.explain.run import run
from core.modules.agent.core.nav.explain import ExplainNavStep, route

from core.modules.agent.evaluate.intent.explain import (
    EXPLAIN_CODE,
    EXPLAIN_CODE_INSUFFICIENT,
    EXPLAIN_CONCEPT,
    EXPLAIN_CONCEPT_INSUFFICIENT,
    EXPLAIN_EXTERNAL,
    EXPLAIN_REPORT_ENOUGH,
    EXPLAIN_REPORT_NEED_SEARCH,
)


@pytest.mark.parametrize("text", EXPLAIN_EXTERNAL)
def test_external_call_search(text: str):
    assert classify_branch(text) == BRANCH_EXTERNAL
    assert route(text) == "call:search"
    stopped = run(text, session_id="e1", follow_call=False)
    assert stopped.status == "call" and stopped.call_intent == "search"
    assert stopped.return_to == "explain/reply"
    followed = run(
        text,
        session_id="e1b",
        follow_call=True,
        extras={"web_hit": {"text": "stub web hit"}},
    )
    assert followed.status == "done" and followed.output


@pytest.mark.parametrize("text", EXPLAIN_CONCEPT)
def test_concept_to_reply(text: str):
    assert classify_branch(text) == BRANCH_CONCEPT
    out = run(text, session_id="e2")
    assert out.status == "done"
    assert out.output
    assert "guided_template" not in (out.short_patch or {}).get("path", [])


@pytest.mark.parametrize("text", EXPLAIN_CONCEPT_INSUFFICIENT)
def test_concept_insufficient_call(text: str):
    stopped = run(
        text, session_id="e3", extras={"wiki_enough": False}, follow_call=False
    )
    assert stopped.status == "call" and stopped.call_intent == "search"
    assert stopped.return_to == "explain/reply"


@pytest.mark.parametrize("text", EXPLAIN_REPORT_ENOUGH)
def test_report_enough_guided(text: str):
    assert classify_branch(text) == BRANCH_REPORT
    out = run(text, session_id="e4", extras={"wiki_hit": True})
    assert out.status == "done"
    assert out.short_patch.get("use_guided_template") is True


@pytest.mark.parametrize("text", EXPLAIN_REPORT_NEED_SEARCH)
def test_report_call_search(text: str):
    assert classify_branch(text) == BRANCH_REPORT
    stopped = run(
        text,
        session_id="e5",
        extras={"wiki_enough": False},
        follow_call=False,
    )
    assert stopped.status == "call"
    assert stopped.call_intent == "search"
    assert stopped.return_to == "explain/guided_template"

    followed = run(
        text,
        session_id="e5b",
        extras={"wiki_enough": False, "web_hit": {"text": "stub web hit"}},
        follow_call=True,
    )
    assert followed.status == "done"
    assert followed.short_patch.get("use_guided_template") is True


@pytest.mark.parametrize("text", EXPLAIN_CODE)
def test_code_to_reply(text: str):
    assert classify_branch(text) == BRANCH_CODE
    assert route(text) == "explain/gather_code"
    out = run(text, session_id="e6")
    assert out.status == "done"
    assert out.output


@pytest.mark.parametrize("text", EXPLAIN_CODE_INSUFFICIENT)
def test_code_insufficient_call(text: str):
    stopped = run(
        text, session_id="e7", extras={"wiki_enough": False}, follow_call=False
    )
    assert stopped.status == "call" and stopped.call_intent == "search"
    assert stopped.return_to == "explain/reply"


def test_nav_step_external():
    from core.modules.agent.core.infra.loop.types import StepContext

    out = ExplainNavStep().run(
        StepContext(user_text=EXPLAIN_EXTERNAL[0], session_id="n")
    )
    assert out.status == "call"
    assert out.call_intent == "search"


def test_gather_concept_invokes_knowledge(monkeypatch):
    from core.modules.agent.core.infra.loop.types import StepContext
    from core.modules.agent.core.intents.explain.chains import gather as mod
    from core.modules.agent.core.intents.explain.chains.gather import (
        ExplainGatherConceptChain,
    )

    calls = []

    def fake_invoke(step, catalog, name, arguments=None, *, short=None):
        calls.append(name)
        if name == "search_knowledge":
            return {
                "ok": True,
                "denied": False,
                "name": name,
                "result": {
                    "ok": True,
                    "hits": [
                        {
                            "path": "wiki/strategy/config_strategy_settings.md",
                            "text": "策略 settings SSOT 在模块 strategy；USER_GUIDE",
                            "score": 120,
                        }
                    ],
                },
                "error": None,
            }
        if name == "read_file":
            return {
                "ok": True,
                "denied": False,
                "name": name,
                "result": {
                    "ok": True,
                    "content": "# Strategy USER_GUIDE\n怎么配 settings",
                },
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
    out = ExplainGatherConceptChain().run(
        StepContext(user_text="怎么配置策略 settings", session_id="g1")
    )
    assert "search_knowledge" in calls
    assert out.short_patch.get("wiki_enough") is True
    assert out.short_patch.get("explain_hits")


def test_reply_uses_explain_hits():
    from core.modules.agent.core.infra.loop.types import StepContext
    from core.modules.agent.core.intents.explain.chains.reply import ExplainReplyChain

    out = ExplainReplyChain().run(
        StepContext(
            user_text="夏普怎么算",
            session_id="r1",
            short={
                "path": ["gather_concept"],
                "explain_hits": [
                    {
                        "source": "wiki",
                        "path": "a.md",
                        "text": "日频盯市夏普",
                    }
                ],
            },
        )
    )
    assert "日频盯市夏普" in (out.output or "")
    assert "依据本机材料" in (out.output or "")


def test_gather_report_prefers_task_strategy(monkeypatch):
    from core.modules.agent.core.infra.loop.types import StepContext
    from core.modules.agent.core.infra.memory import task_memory as tm
    from core.modules.agent.core.intents.explain.chains import gather as mod
    from core.modules.agent.core.intents.explain.chains.gather import (
        ExplainGatherReportChain,
    )

    sid = "e_report_task"
    tm.open_task(sid, kind="strategy.author", goal="回测均线")
    tm.patch_task(sid, binding_updates={"strategy_key": "ma_cross"})
    seen = {}

    def fake_invoke(step, catalog, name, arguments=None, *, short=None):
        if name == "list_strategy_summaries":
            return {
                "ok": True,
                "denied": False,
                "name": name,
                "result": {
                    "ok": True,
                    "summaries": [
                        {"key": "other_first", "name": "other_first"},
                        {"key": "ma_cross", "name": "ma_cross"},
                    ],
                },
                "error": None,
            }
        if name == "read_report":
            seen["key"] = (arguments or {}).get("key")
            return {
                "ok": True,
                "denied": False,
                "name": name,
                "result": {"ok": True, "summary": "ma_cross 回撤 12%"},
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
    out = ExplainGatherReportChain().run(
        StepContext(user_text="读一下这份报告", session_id=sid)
    )
    assert seen.get("key") == "ma_cross"
    hits = out.short_patch.get("explain_hits") or []
    assert any("ma_cross" in str(h.get("text") or "") for h in hits)


def _empty_invoke(step, catalog, name, arguments=None, *, short=None):
    return {
        "ok": True,
        "denied": False,
        "name": name,
        "result": {"ok": True, "hits": [], "count": 0},
        "error": None,
    }


def _low_score_invoke(step, catalog, name, arguments=None, *, short=None):
    """检索有返回但分数低于相关性阈值（换主题蹭词）。"""
    if name == "search_knowledge":
        return {
            "ok": True,
            "denied": False,
            "name": name,
            "result": {
                "ok": True,
                "hits": [
                    {
                        "path": "wiki/strategy/run_backtest.md",
                        "text": "如何跑回测",
                        "score": 3,
                    }
                ],
            },
            "error": None,
        }
    return {
        "ok": True,
        "denied": False,
        "name": name,
        "result": {"ok": True},
        "error": None,
    }


def test_gather_low_score_hits_are_miss(monkeypatch):
    """底线：不相干低分命中不许当「找到了」（防瞎编答案）。"""
    from core.modules.agent.core.infra.loop.types import StepContext
    from core.modules.agent.core.intents.explain.chains import gather as mod
    from core.modules.agent.core.intents.explain.chains.gather import (
        ExplainGatherConceptChain,
    )

    monkeypatch.setattr(mod, "invoke_allowed", _low_score_invoke)
    out = ExplainGatherConceptChain().run(
        StepContext(user_text="量子纠缠对回测有什么影响", session_id="g0low")
    )
    assert out.short_patch.get("wiki_enough") is False
    assert out.miss is True
    # 材料仍记录（trace 可见），但不作为答案依据
    assert (out.short_patch.get("explain_hits") or [])[0].get("score") == 3


def test_gather_zero_hits_is_miss(monkeypatch):
    """知识检索零命中：不允许装作「够」，miss 必须显式。"""
    from core.modules.agent.core.infra.loop.types import StepContext
    from core.modules.agent.core.intents.explain.chains import gather as mod
    from core.modules.agent.core.intents.explain.chains.gather import (
        ExplainGatherConceptChain,
    )

    monkeypatch.setattr(mod, "invoke_allowed", _empty_invoke)
    out = ExplainGatherConceptChain().run(
        StepContext(user_text="一个查不到的冷门概念", session_id="g0")
    )
    assert out.short_patch.get("wiki_enough") is False
    assert out.miss is True
    assert not (out.short_patch.get("explain_hits") or [])


def test_gather_zero_hits_calls_search(monkeypatch):
    """gather 零命中 → decide → call search（不许静默出 stub）。"""
    from core.modules.agent.core.intents.explain.chains import gather as mod

    monkeypatch.setattr(mod, "invoke_allowed", _empty_invoke)
    stopped = run(
        "这个冷门概念文档里怎么讲",
        session_id="g0run",
        follow_call=False,
    )
    assert stopped.status == "call"
    assert stopped.call_intent == "search"


def test_reply_zero_hits_honest_miss():
    """explain 收敛零材料：说「没查到」，禁止自信 stub。"""
    from core.modules.agent.core.infra.loop.types import StepContext
    from core.modules.agent.core.intents.explain.chains.reply import ExplainReplyChain

    out = ExplainReplyChain().run(
        StepContext(user_text="一个查不到的冷门概念", session_id="r0", short={})
    )
    text = out.output or ""
    assert "没查到" in text
    assert "按产品文档帮您讲清楚" not in text


def test_reply_passes_through_search_materials():
    """call search 带回的答复须透传给用户，不许被 stub 覆盖。"""
    from core.modules.agent.core.infra.loop.types import StepContext
    from core.modules.agent.core.intents.explain.chains.reply import ExplainReplyChain

    out = ExplainReplyChain().run(
        StepContext(
            user_text="这个冷门概念文档里怎么讲",
            session_id="r0s",
            short={"search_materials": "外网检索结果：……"},
        )
    )
    assert (out.output or "").strip() == "外网检索结果：……"


def test_guided_template_zero_hits_uses_search_text():
    """报告支路零材料：优先透传 search 答复；都没有才提示点名报告。"""
    from core.modules.agent.core.infra.loop.types import StepContext
    from core.modules.agent.core.intents.explain.chains.guided_template import (
        ExplainGuidedTemplateChain,
    )

    with_search = ExplainGuidedTemplateChain().run(
        StepContext(
            user_text="报告里这笔回撤怎么回事",
            session_id="gt1",
            short={"search_materials": "搜索侧已核对：……"},
        )
    )
    assert "搜索侧已核对：……" in (with_search.output or "")

    without = ExplainGuidedTemplateChain().run(
        StepContext(
            user_text="报告里这笔回撤怎么回事", session_id="gt2", short={}
        )
    )
    assert "尚未取到报告正文" in (without.output or "")


def _fake_synth_reply(monkeypatch, payload_json: str):
    from core.modules.agent.core.infra.llm import complete as complete_mod

    def fake_complete(messages, **kwargs):
        class _R:
            reply = payload_json
            usage: ClassVar[dict] = {}
            ntq = None
            model = "stub"
            provider_id = "stub"

        return _R()

    monkeypatch.setattr(complete_mod, "complete_result", fake_complete)


def test_decide_synthesizes_draft(monkeypatch):
    """合成成功：relevant+answer → explain_draft 落 short，continue 收敛链。"""
    from core.modules.agent.core.infra.loop.types import StepContext
    from core.modules.agent.core.intents.explain.chains.decide import (
        ExplainDecideConceptChain,
    )

    _fake_synth_reply(
        monkeypatch,
        '{"relevant": true, "answer": "止盈止损在策略 settings 里配。"}',
    )
    out = ExplainDecideConceptChain().run(
        StepContext(
            user_text="怎么设置止盈止损",
            session_id="d1",
            provider_id="stub",
            short={
                "wiki_enough": True,
                "explain_hits": [
                    {"source": "wiki", "path": "a.md", "text": "止盈止损", "score": 14}
                ],
            },
        )
    )
    assert out.status == "continue"
    assert out.next == "explain/reply"
    assert out.short_patch.get("explain_draft") == "止盈止损在策略 settings 里配。"
    assert out.short_patch.get("enough_reason") == "llm_synth"


def test_decide_llm_reject_calls_search(monkeypatch):
    """合成判不相干（蹭词材料）→ call search。"""
    from core.modules.agent.core.infra.loop.types import StepContext
    from core.modules.agent.core.intents.explain.chains.decide import (
        ExplainDecideConceptChain,
    )

    _fake_synth_reply(monkeypatch, '{"relevant": false}')
    out = ExplainDecideConceptChain().run(
        StepContext(
            user_text="量子纠缠对回测有什么影响",
            session_id="d2",
            provider_id="stub",
            short={
                "wiki_enough": True,
                "explain_hits": [
                    {"source": "wiki", "path": "b.md", "text": "如何跑回测", "score": 16}
                ],
            },
        )
    )
    assert out.status == "call"
    assert out.call_intent == "search"
    assert out.short_patch.get("enough_reason") == "llm_reject"


def test_decide_synth_failure_keeps_lexical(monkeypatch):
    """合成失败 → 沿用词面闸结论（无草稿，reply 模板降级）。"""
    from core.modules.agent.core.infra.llm import complete as complete_mod

    def boom(messages, **kwargs):
        raise RuntimeError("provider down")

    monkeypatch.setattr(complete_mod, "complete_result", boom)
    from core.modules.agent.core.infra.loop.types import StepContext
    from core.modules.agent.core.intents.explain.chains.decide import (
        ExplainDecideConceptChain,
    )

    out = ExplainDecideConceptChain().run(
        StepContext(
            user_text="怎么设置止盈止损",
            session_id="d3",
            provider_id="stub",
            short={
                "wiki_enough": True,
                "explain_hits": [
                    {"source": "wiki", "path": "a.md", "text": "止盈止损", "score": 14}
                ],
            },
        )
    )
    assert out.status == "continue"
    assert not (out.short_patch or {}).get("explain_draft")


def test_reply_prefers_short_draft():
    """reply 优先呈现 decide 合成的草稿。"""
    from core.modules.agent.core.infra.loop.types import StepContext
    from core.modules.agent.core.intents.explain.chains.reply import ExplainReplyChain

    out = ExplainReplyChain().run(
        StepContext(
            user_text="怎么设置止盈止损",
            session_id="r9",
            short={
                "explain_draft": "止盈止损在策略 settings 里配。",
                "explain_hits": [{"source": "wiki", "path": "a.md", "text": "旧材料"}],
            },
        )
    )
    assert (out.output or "").strip() == "止盈止损在策略 settings 里配。"


def test_gather_doc_selection_reads_page(monkeypatch):
    """LLM 选卡选中 → 经 read_knowledge_doc 读整页 → 材料带 wiki_doc 且算相关。"""
    from core.modules.agent.core.infra.loop.types import StepContext
    from core.modules.agent.core.intents.explain import doc_select as ds_mod
    from core.modules.agent.core.intents.explain.chains import gather as mod
    from core.modules.agent.core.intents.explain.chains.gather import (
        ExplainGatherConceptChain,
    )

    monkeypatch.setattr(
        ds_mod,
        "select_documents",
        lambda question, catalog, **kw: ["wiki/goal_management.md"],
    )

    def fake_invoke(step, catalog, name, arguments=None, *, short=None):
        if name == "search_knowledge":
            return {
                "ok": True,
                "denied": False,
                "name": name,
                "result": {"ok": True, "hits": [], "count": 0},
                "error": None,
            }
        if name == "read_knowledge_doc":
            assert (arguments or {}).get("path") == "wiki/goal_management.md"
            return {
                "ok": True,
                "denied": False,
                "name": name,
                "result": {"ok": True, "content": "# 目标管理\n止盈止损 stages 写法"},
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
    out = ExplainGatherConceptChain().run(
        StepContext(
            user_text="怎么设置止盈止损",
            session_id="sel1",
            provider_id="stub",
            short={},
        )
    )
    hits = out.short_patch.get("explain_hits") or []
    assert any(h.get("source") == "wiki_doc" for h in hits)
    assert out.short_patch.get("wiki_enough") is True
    assert out.miss is not True


def test_gather_doc_selection_failure_falls_back(monkeypatch):
    """选卡失败 → 空选，退词面召回；不炸、不瞎编。"""
    from core.modules.agent.core.infra.loop.types import StepContext
    from core.modules.agent.core.intents.explain import doc_select as ds_mod
    from core.modules.agent.core.intents.explain.chains import gather as mod
    from core.modules.agent.core.intents.explain.chains.gather import (
        ExplainGatherConceptChain,
    )

    def boom(*a, **k):
        raise RuntimeError("provider down")

    monkeypatch.setattr(ds_mod, "select_documents", boom)
    monkeypatch.setattr(mod, "invoke_allowed", _empty_invoke)
    out = ExplainGatherConceptChain().run(
        StepContext(
            user_text="怎么设置止盈止损",
            session_id="sel2",
            provider_id="stub",
            short={},
        )
    )
    assert out.short_patch.get("wiki_enough") is False
    assert out.miss is True


def test_gather_canonical_dereference_reads_module_doc(monkeypatch):
    """薄入口 canonical 指针自动解引用：真正文（模块 SSOT）进材料，一跳不递归。"""
    from core.modules.agent.core.infra.loop.types import StepContext
    from core.modules.agent.core.intents.explain import doc_select as ds_mod
    from core.modules.agent.core.intents.explain.chains import gather as mod
    from core.modules.agent.core.intents.explain.chains.gather import (
        ExplainGatherConceptChain,
    )

    monkeypatch.setattr(
        ds_mod,
        "select_documents",
        lambda question, catalog, **kw: ["wiki/goal_management.md"],
    )
    seen = {}

    def fake_invoke(step, catalog, name, arguments=None, *, short=None):
        if name == "search_knowledge":
            return {
                "ok": True,
                "denied": False,
                "name": name,
                "result": {"ok": True, "hits": [], "count": 0},
                "error": None,
            }
        if name == "read_knowledge_doc":
            return {
                "ok": True,
                "denied": False,
                "name": name,
                "result": {
                    "ok": True,
                    "content": "# 目标管理（薄入口）",
                    "canonical_docs": ["strategy:USER_GUIDE.md"],
                },
                "error": None,
            }
        if name == "read_file":
            seen["read_file"] = dict(arguments or {})
            return {
                "ok": True,
                "denied": False,
                "name": name,
                "result": {"ok": True, "content": "# strategy USER_GUIDE 正文……"},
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
    out = ExplainGatherConceptChain().run(
        StepContext(
            user_text="怎么设置止盈止损",
            session_id="sel3",
            provider_id="stub",
            short={},
        )
    )
    assert seen.get("read_file") == {
        "root": "module_doc",
        "module": "strategy",
        "path": "USER_GUIDE.md",
    }
    hits = out.short_patch.get("explain_hits") or []
    assert any(h.get("source") == "module_doc" for h in hits)
    assert out.short_patch.get("wiki_enough") is True


def test_ranked_module_doc_first_and_dedupe_by_path():
    """排序契约：真正文最前、同 path 只留一位（薄壳不得挤占真正文窗口）。"""
    from core.modules.agent.core.intents.explain.chains.gather import _ranked

    materials = [
        {"source": "wiki", "path": "wiki/a.md", "text": "词面片段", "score": 28},
        {"source": "wiki_doc", "path": "wiki/a.md", "text": "薄壳", "score": 100},
        {"source": "module_doc", "path": "strategy/docs/a.md", "text": "真正文"},
        {"source": "wiki", "path": "wiki/b.md", "text": "片段", "score": 18},
    ]
    ranked = _ranked(materials)
    assert [m["source"] for m in ranked] == [
        "module_doc",
        "wiki_doc",
        "wiki",
    ]
    # wiki/a.md 的词面片段被同 path 的选卡正文挤掉；b.md 片段保留
    assert {m["path"] for m in ranked} == {
        "strategy/docs/a.md",
        "wiki/a.md",
        "wiki/b.md",
    }


def test_synth_window_quotas_keep_lexical_slots():
    """窗口配额：module≤3、wiki_doc≤2、词面保底≥2（评审二的最坏场景必须兜住）。"""
    from core.modules.agent.core.intents.explain.chains.decide import _synth_window

    # 最坏情况：6 真正文 + 3 选卡页 + 10 词面 → 词面必须还有 2 位
    six_module = [
        {"source": "module_doc", "path": f"m/docs/{i}.md", "text": "真正文"}
        for i in range(6)
    ]
    three_wiki = [
        {"source": "wiki_doc", "path": f"wiki/w{i}.md", "text": "选卡页"}
        for i in range(3)
    ]
    ten_lexical = [
        {"source": "wiki", "path": f"wiki/lex{i}.md", "text": "片段", "score": 20 - i}
        for i in range(10)
    ]
    window = _synth_window(six_module + three_wiki + ten_lexical)
    sources = [m["source"] for m in window]
    assert len(window) == 6
    assert sources.count("module_doc") == 3
    assert sources.count("wiki_doc") == 1  # 6 位装不下 3+2+2，选卡页让出 1 位
    assert sources.count("wiki") == 2  # 词面保底 2 位（评审二的最坏场景兜住）

    # 词面只有 1 条：保底位给 1，名额回填真正文（5 真 + 1 词）
    window2 = _synth_window(six_module + ten_lexical[:1])
    s2 = [m["source"] for m in window2]
    assert s2.count("module_doc") == 5 and s2.count("wiki") == 1

    # 无词面：6 位全给真正文/选卡页（真 4 + 选卡页 2）
    window3 = _synth_window(six_module + three_wiki)
    s3 = [m["source"] for m in window3]
    assert s3.count("module_doc") == 4 and s3.count("wiki_doc") == 2


def test_gather_lexical_exact_short_circuits_selection(monkeypatch):
    """词面精确子串命中（≥100）不再打选卡模型（省一次调用）。"""
    from core.modules.agent.core.infra.loop.types import StepContext
    from core.modules.agent.core.intents.explain import doc_select as ds_mod
    from core.modules.agent.core.intents.explain.chains import gather as mod
    from core.modules.agent.core.intents.explain.chains.gather import (
        ExplainGatherConceptChain,
    )

    def must_not_select(*a, **k):
        raise AssertionError("精确命中不应打选卡模型")

    monkeypatch.setattr(ds_mod, "select_documents", must_not_select)

    def fake_invoke(step, catalog, name, arguments=None, *, short=None):
        if name == "search_knowledge":
            return {
                "ok": True,
                "denied": False,
                "name": name,
                "result": {
                    "ok": True,
                    "hits": [
                        {"path": "wiki/strategy/run_backtest.md", "text": "如何跑回测", "score": 100}
                    ],
                },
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
    out = ExplainGatherConceptChain().run(
        StepContext(
            user_text="如何运行回测",
            session_id="sel4",
            provider_id="stub",
            short={},
        )
    )
    assert out.short_patch.get("wiki_enough") is True

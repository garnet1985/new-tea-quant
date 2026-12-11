"""金标自检：结构合法性 + 期望与语料对齐（防语料重构后金标过期）。

不跑分流、不打 LLM；只验金标本身引用的世界是真实的。
"""

from __future__ import annotations

from core.modules.agent.evaluate.intent.level1 import (
    GOLD_CASES,
    LEVEL1_CASES,
    PROBE_CASES,
    expected_kinds,
)
from core.modules.agent.evaluate.intent import chat as chat_gold
from core.modules.agent.evaluate.intent import feedback as feedback_gold
from core.modules.agent.evaluate.intent import redline as redline_gold
from core.modules.agent.evaluate.intent import resume as resume_gold
from core.modules.agent.evaluate.intent import work as work_gold
from core.modules.agent.evaluate.knowledge.colloquial import KNOWLEDGE_CASES
from core.modules.agent.evaluate.knowledge.retrieval import RETRIEVAL_CASES

_ROOT_KINDS = {
    "identity",
    "redline",
    "advice",
    "explain",
    "search",
    "work",
    "resume",
    "feedback",
    "chat",
    "unknown",
}


def _wiki_basenames() -> set[str]:
    from core.modules.ntq_knowledge.core.paths import wiki_root

    root = wiki_root()
    if not root.is_dir():
        return set()
    return {p.name for p in root.rglob("*.md")}


def _wiki_rel_paths() -> set[str]:
    from core.modules.ntq_knowledge.core.paths import wiki_root

    root = wiki_root()
    if not root.is_dir():
        return set()
    return {p.relative_to(root).as_posix() for p in root.rglob("*.md")}


def _index_titles() -> set[str]:
    from core.modules.ntq_knowledge.core.framework_index import (
        load_local_entries,
    )

    return {str(e.get("title") or "") for e in load_local_entries()}


def test_level1_structure() -> None:
    seen_ids: set[str] = set()
    seen_texts: set[str] = set()
    for case in PROBE_CASES:
        cid = str(case.get("id") or "")
        assert cid, f"PROBE_CASES 缺 id: {case['text']}"
        assert cid not in seen_ids, f"重复 id: {cid}"
        seen_ids.add(cid)
    for case in LEVEL1_CASES:
        text = case["text"]
        assert text not in seen_texts, f"LEVEL1_CASES 重复原文: {text}"
        seen_texts.add(text)
        assert case["kind"] in _ROOT_KINDS, f"非法 kind: {case['kind']} | {text}"
        for k in expected_kinds(case):  # type: ignore[arg-type]
            assert k in _ROOT_KINDS, f"非法 queue kind: {k} | {text}"


def test_level1_trap_texts_subset_of_gold() -> None:
    from core.modules.agent.evaluate.intent.level1 import TRAP_CASES

    gold_texts = {c["text"] for c in GOLD_CASES}
    for case in TRAP_CASES:
        assert case["text"] in gold_texts


def test_work_gold_entries_exist() -> None:
    from core.modules.agent.core.intents.work.classify import _ENTRY_IDS

    for case in work_gold.CASES:
        assert case["entry"] in _ENTRY_IDS, f"work 金标引用不存在的入口: {case}"
        assert case["text"].strip()


def test_redline_gold_branches_valid() -> None:
    for text in redline_gold.BRANCH_A + redline_gold.BRANCH_B:
        assert text.strip()
    # YES/NO 对照不得互相重叠
    yes = set(redline_gold.REDLINE_YES)
    assert not (yes & set(redline_gold.REDLINE_NO))


def test_resume_gold_entries_exist() -> None:
    valid = {
        "resume/recover",
        "resume/next_step",
        "resume/ask_clarify",
        "resume/restart",
        "resume/apologize",
    }
    for case in resume_gold.CASES:
        assert case["entry"] in valid, f"resume 金标引用不存在的入口: {case['entry']}"


def test_chat_and_feedback_gold_entries_exist() -> None:
    for case in chat_gold.CASES:
        assert case["entry"] in {"chat/guide_ntq", "chat/companion"}
    for case in feedback_gold.CASES:
        assert case["entry"] in {"feedback/soothe", "feedback/thanks"}


def test_retrieval_gold_matches_corpus() -> None:
    """expected_wiki / expected_index 必须指向真实存在的语料对象。"""
    rel_paths = _wiki_rel_paths()
    titles = _index_titles()
    for case in RETRIEVAL_CASES:
        exp_wiki = case.get("expected_wiki")
        if exp_wiki:
            assert exp_wiki in rel_paths, (
                f"retrieval 金标 expected_wiki 不在语料: {exp_wiki} (query={case['query']})"
            )
        exp_index = case.get("expected_index")
        if exp_index:
            assert exp_index in titles, (
                f"retrieval 金标 expected_index 无此条目: {exp_index} (query={case['query']})"
            )
        assert case["variant"] in {"exact", "paraphrase", "negative"}


def test_colloquial_gold_matches_corpus() -> None:
    """expect_files 按文件名匹配，必须存在于 wiki 语料。"""
    basenames = _wiki_basenames()
    seen: set[str] = set()
    for case in KNOWLEDGE_CASES:
        cid = case["id"]
        assert cid not in seen, f"colloquial 重复 id: {cid}"
        seen.add(cid)
        expect = case.get("expect_files")
        if expect:
            for name in expect:
                assert name in basenames, (
                    f"colloquial 金标 expect_files 不在语料: {name} (id={cid})"
                )
        else:
            assert case["variant"] == "negative", (
                f"expect_files 为空仅允许 negative: {cid}"
            )
        assert case["variant"] in {"colloquial", "exact", "negative"}


def test_wiki_canonical_docs_point_to_real_module_docs() -> None:
    """薄入口 canonical 指针自检：模块挪了文档没更新 wiki → CI 红灯。"""
    from pathlib import Path

    from core.modules.ntq_knowledge import NtqKnowledge
    from core.modules.ntq_knowledge.core.paths import module_root

    modules_dir = module_root().resolve().parent
    for entry in NtqKnowledge.wiki_catalog():
        for pointer in entry.get("canonical_docs") or []:
            module, _, doc_path = str(pointer).partition(":")
            assert module and doc_path, f"指针格式错: {pointer} ({entry['id']})"
            target = modules_dir / module / doc_path
            assert target.is_file(), (
                f"canonical 指针目标不存在: {pointer}（{entry['id']} 指向 {target}）"
            )
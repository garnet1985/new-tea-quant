"""进度回合记下真实步骤和工具次数。"""

from __future__ import annotations

import threading

from core.modules.agent.core.turn_jobs import get_turn_progress, start_turn


def test_note_tool_is_visible_on_progress() -> None:
    from core.modules.agent.core.turn_jobs import note_tool

    noted = threading.Event()
    release = threading.Event()

    def run_fn(_text, session_id=None, provider_id=None):
        del session_id, provider_id
        note_tool("strategy_ops", {"action": "patch"})
        noted.set()
        release.wait(2)
        return {"reply": "ok", "catfood_spent": 0}

    payload = start_turn(
        content="放宽条件",
        session_id="turn_activity_patch",
        provider_id=None,
        run_fn=run_fn,
    )
    assert noted.wait(2)
    progress = get_turn_progress(payload["turnId"])
    assert progress is not None
    assert progress["toolCount"] == 1
    assert progress["step"] == "正在修改策略条件"
    release.set()


def test_llm_progress_labels_live_in_turn_jobs() -> None:
    """UI 文案 SSOT 在 turn_jobs（infra 只报 phase/intent 枚举）；选卡/合成路径也有进度。"""
    from core.modules.agent.core.turn_jobs import note_llm_progress

    noted = threading.Event()
    release = threading.Event()

    def run_fn(_text, session_id=None, provider_id=None):
        del session_id, provider_id
        note_llm_progress("navigate")
        note_llm_progress("explain_doc_select", "navigate")
        note_llm_progress("explain_synth", "act")
        noted.set()
        release.wait(2)
        return {"reply": "ok", "catfood_spent": 0}

    payload = start_turn(
        content="问个问题",
        session_id="turn_activity_llm",
        provider_id=None,
        run_fn=run_fn,
    )
    assert noted.wait(2)
    progress = get_turn_progress(payload["turnId"])
    assert progress is not None
    assert progress["step"] == "正在整理答案"
    release.set()

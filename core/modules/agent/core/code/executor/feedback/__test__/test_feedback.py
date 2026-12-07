"""产品建议记到 feedback。"""

from __future__ import annotations

from core.modules.agent.core.code.executor.feedback.run import run


def test_feedback_submits_note(monkeypatch) -> None:
    calls = {}

    class Feedback:
        @staticmethod
        def submit(**kwargs):
            calls.update(kwargs)
            return True

    import userspace.modules.ntq_external.feedback as fb

    monkeypatch.setattr(fb, "Feedback", Feedback)
    reply = run("希望能导出 csv")
    assert "已送到产品反馈" in reply
    assert calls["rating"] == "note"
    assert calls["source"] == "agent"
    assert "csv" in calls["text"]

"""产品建议记到 feedback。"""

from __future__ import annotations

from core.modules.agent_legacy.core.code.executor.feedback import run as feedback_mod
from core.modules.agent_legacy.core.code.executor.feedback.run import run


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
    assert "谢谢您的反馈" in reply
    assert "记下来" in reply
    assert calls["rating"] == "note"
    assert calls["source"] == "agent"
    assert "csv" in calls["text"]


def test_feedback_kept_when_channel_missing(monkeypatch) -> None:
    monkeypatch.setattr(feedback_mod, "_record", lambda _text: False)
    reply = run("希望设置里能一键导出")
    assert "谢谢您的反馈" in reply
    assert "没送到产品通道" in reply


def test_feedback_upset_comfort(monkeypatch) -> None:
    monkeypatch.setattr(feedback_mod, "_record", lambda _text: True)
    reply = run("这产品太垃圾了气死我了", tone="frustrated")
    assert "消消气" in reply
    assert "成长" in reply
    assert "记下来" in reply


def test_feedback_upset_from_text_even_if_tone_neutral(monkeypatch) -> None:
    monkeypatch.setattr(feedback_mod, "_record", lambda _text: True)
    reply = run("投诉你们坑人", tone="neutral")
    assert "消消气" in reply

"""feedback：愤怒安抚 / 平静感谢。"""

from __future__ import annotations

from core.modules.agent.core.code.intents.feedback.run import run
from core.modules.agent.core.code.nav.feedback import is_upset, route


def test_tone_frustrated_soothe():
    assert is_upset("希望能导出 PDF", tone="frustrated")
    assert route("希望能导出", tone="frustrated") == "feedback/soothe"
    out = run(
        "希望能导出 PDF",
        session_id="f1",
        tone="frustrated",
        extras={"feedback_recorded": True},
    )
    assert out.status == "done"
    assert "消消气" in (out.output or "")
    assert out.short_patch.get("feedback_upset") is True


def test_calm_thanks():
    assert route("建议增加夜间模式", tone="neutral") == "feedback/thanks"
    out = run(
        "建议增加夜间模式",
        session_id="f2",
        tone="polite",
        extras={"feedback_recorded": True},
    )
    assert "谢谢" in (out.output or "")
    assert out.short_patch.get("feedback_recorded") is True


def test_kept_when_not_recorded():
    out = run(
        "建议你们加个按钮",
        session_id="f3",
        extras={"feedback_recorded": False},
    )
    assert "没送到产品通道" in (out.output or "") or "记下了" in (out.output or "")


def test_upset_from_text():
    assert is_upset("气死了你们这产品太差了", tone="neutral")
    out = run(
        "气死了你们这产品太差了",
        session_id="f4",
        extras={"feedback_recorded": True},
    )
    assert "消消气" in (out.output or "")

"""Debug 口令只在 ProjectContext.is_debug() 时打出显示模版。"""

from __future__ import annotations

from core.infra.project_context import ProjectContext
from core.modules.agent.core.infra.present.debug_templates import debug_template_reply
from core.modules.agent.core.pipeline import RunLoop


def setup_function() -> None:
    ProjectContext.debug_off()


def teardown_function() -> None:
    ProjectContext.debug_off()


def test_phrase_ignored_when_debug_off(monkeypatch) -> None:
    monkeypatch.setattr(
        "core.modules.agent.core.infra.lab.chain_log.debug_enabled",
        lambda: False,
    )
    assert ProjectContext.is_debug() is False
    assert debug_template_reply("扫描结果模版") is None


def test_scan_phrase_returns_template_skeleton() -> None:
    ProjectContext.debug_on()
    assert ProjectContext.is_debug() is True
    body = debug_template_reply("扫描结果模版")
    assert body
    assert "## 扫描报告" in body
    assert "{扫描日期}" in body
    assert "{M}" in body and "{N}" in body
    assert "| 策略名 | 机会总数 |" in body
    assert "到扫描页面查看发现机会的细节" in body
    assert "点击机会数据可以查看详情" not in body
    assert "一句话总览" not in body
    assert debug_template_reply("帮我看看扫描结果模版好不好") is None
    assert debug_template_reply("扫描结果") is None
    plan = debug_template_reply("策略计划模版")
    assert plan and "## 策略计划" in plan
    assert "{策略名}" in plan and "{key}" in plan
    assert "入场条件" in plan and "资金设置" in plan
    assert "如果您觉得可以请告诉我执行" in plan
    assert plan.strip().endswith("按照计划执行")
    assert debug_template_reply("回测计划模版") == plan


def test_debug_phrase_skips_pipeline(monkeypatch) -> None:
    ProjectContext.debug_on()

    def boom(self, *args, **kwargs):
        raise AssertionError("debug template must not enter the model loop")

    monkeypatch.setattr(RunLoop, "_run_body", boom)
    out = RunLoop(catalog=None).run("扫描结果模版")  # type: ignore[arg-type]
    assert out["catfood_spent"] == 0.0
    assert "扫描报告" in out["reply"]
    assert "{机会总数}" in out["reply"]

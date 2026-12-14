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
    assert debug_template_reply("测试扫描报告") is None


def test_one_command_per_template() -> None:
    ProjectContext.debug_on()
    scan = debug_template_reply("测试扫描报告")
    assert scan and "## 扫描报告" in scan
    assert "{扫描日期}" in scan and "| 策略名 | 机会总数 |" in scan
    assert debug_template_reply("扫描结果模版") is None
    assert debug_template_reply("测试扫描报告好不好") is None
    assert debug_template_reply("扫描报告") is None

    enum_card = debug_template_reply("测试机会盘点报告")
    assert enum_card and "## 机会盘点报告" in enum_card
    assert "下一步建议做价格回测" not in enum_card
    price = debug_template_reply("测试价格回测报告")
    assert price and "信号的基本质量" in price and "资金模拟" not in price
    capital = debug_template_reply("测试投资模拟报告")
    assert capital and "决策模拟" in capital and "/strategy-design/{key}/decision" in capital
    bundled = debug_template_reply("测试策略回测报告")
    assert bundled and "## 机会盘点结果" in bundled and "## 资金模拟" in bundled

    plan = debug_template_reply("测试策略计划")
    assert plan and plan.strip().endswith("按照计划执行")
    assert debug_template_reply("测试机会盘点计划").strip().endswith("执行机会盘点")
    assert debug_template_reply("测试价格回测计划").strip().endswith("执行价格回测")
    assert debug_template_reply("测试投资模拟计划").strip().endswith("执行投资模拟")
    assert debug_template_reply("回测计划模版") is None
    assert debug_template_reply("资金模拟计划模版") is None

    assert "不是全部样本" in debug_template_reply("测试机会盘点个股")
    assert "到期占比" in debug_template_reply("测试价格回测个股")
    assert "合计盈亏" in debug_template_reply("测试投资模拟个股")
    assert "相对当前配置" in debug_template_reply("测试归因报告")
    assert "窗口之间不排名" in debug_template_reply("测试滚动报告")
    assert debug_template_reply("测试标签计划").strip().endswith("按计划计算")
    assert "## 特征标签 · 非时序" in debug_template_reply("测试标签报告")
    market = debug_template_reply("测试市场规则")
    assert market and market.strip().endswith("](/settings/data)")
    assert "按计划新建" not in market
    assert debug_template_reply("测试市场规则计划").strip().endswith("按计划新建")
    assert "系统表的结构不要直接改" in debug_template_reply("测试数据表")
    assert debug_template_reply("测试数据表计划").strip().endswith("按计划新建")
    contract = debug_template_reply("测试数据契约")
    assert contract.strip().endswith("](/advanced/data-contracts)")
    assert debug_template_reply("测试数据契约计划").strip().endswith("按计划新建")
    assert debug_template_reply("测试数据契约报告") is None


def test_debug_phrase_skips_pipeline(monkeypatch) -> None:
    ProjectContext.debug_on()

    def boom(self, *args, **kwargs):
        raise AssertionError("debug template must not enter the model loop")

    monkeypatch.setattr(RunLoop, "_run_body", boom)
    out = RunLoop(catalog=None).run("测试扫描报告")  # type: ignore[arg-type]
    assert out["catfood_spent"] == 0.0
    assert "扫描报告" in out["reply"]
    assert "{机会总数}" in out["reply"]

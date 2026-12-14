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
    enum_card = debug_template_reply("机会盘点报告模版")
    assert enum_card and "## 机会盘点报告" in enum_card
    assert "发现机会的能力" in enum_card
    assert "出现机会的股票分布" in enum_card
    assert "::bar 出现次数超过中位数的股票" in enum_card
    assert "关键发现" in enum_card
    assert "大部分｜少数｜没有" in enum_card
    assert "下一步建议做价格回测" not in enum_card
    assert "/strategy-design/{key}/enum" in enum_card
    assert "一句话总览" not in enum_card
    price = debug_template_reply("价格回测报告模版")
    assert price and "## 价格回测报告" in price
    assert "信号的基本质量" in price
    assert "资金模拟" not in price
    assert "/strategy-design/{key}/price" in price
    assert "一句话总览" not in price
    capital = debug_template_reply("投资模拟报告模版")
    assert capital and "## 投资模拟报告" in capital
    assert "抓住策略里收益较高的那一部分" in capital
    assert "决策模拟" in capital
    assert "助手不会代做" in capital
    assert "/strategy-design/{key}/decision" in capital
    assert "/strategy-design/{key}/portfolio" in capital
    bundled = debug_template_reply("策略回测报告模版")
    assert bundled and "## 策略回测报告" in bundled
    assert "## 机会盘点结果" in bundled
    assert "## 价格回测结果" in bundled
    assert "## 资金模拟" in bundled
    assert "决策模拟" in bundled
    assert "下一步建议做价格回测" not in bundled
    plan = debug_template_reply("策略计划模版")
    assert plan and "## 策略计划" in plan
    assert "{策略名}" in plan and "{key}" in plan
    assert "入场条件" in plan and "资金设置" in plan
    assert "回测时间段" in plan
    assert "如果您觉得可以请告诉我执行" in plan
    assert plan.strip().endswith("按照计划执行")
    assert debug_template_reply("回测计划模版") == plan
    enum_plan = debug_template_reply("机会盘点计划模版")
    assert enum_plan and "## 机会盘点计划" in enum_plan
    assert "核心参数" in enum_plan and "入场条件" in enum_plan
    assert "止盈" in enum_plan and "目标股票" in enum_plan
    assert "初始资金" not in enum_plan
    assert enum_plan.strip().endswith("执行机会盘点")
    price_plan = debug_template_reply("价格回测计划模版")
    assert price_plan and "## 价格回测计划" in price_plan
    assert "信号合并" in price_plan and "成交假设" in price_plan
    assert "出场目标" in price_plan
    assert "初始资金" not in price_plan and "入场条件" not in price_plan
    assert price_plan.strip().endswith("执行价格回测")
    capital_plan = debug_template_reply("投资模拟计划模版")
    assert capital_plan and "## 投资模拟计划" in capital_plan
    assert debug_template_reply("资金模拟计划模版") == capital_plan
    assert debug_template_reply("资金回测计划模版") == capital_plan
    assert "初始资金" in capital_plan and "分配方式" in capital_plan
    assert "入场条件" not in capital_plan and "止盈" not in capital_plan
    assert capital_plan.strip().endswith("执行投资模拟")
    enum_slice = debug_template_reply("机会盘点个股模版")
    assert enum_slice and "## 机会盘点个股" in enum_slice
    assert debug_template_reply("机会盘点单股模版") == enum_slice
    assert "不是全部样本" in enum_slice
    assert "| 代码 | 名称 | 机会数 |" in enum_slice
    assert "价格回测" not in enum_slice
    assert "/strategy-design/{key}/enum" in enum_slice
    price_slice = debug_template_reply("价格回测个股模版")
    assert price_slice and "## 价格回测个股" in price_slice
    assert debug_template_reply("价格回测单股模版") == price_slice
    assert "平均每笔" in price_slice and "到期占比" in price_slice
    assert "资金模拟" not in price_slice
    assert "/strategy-design/{key}/price" in price_slice
    capital_slice = debug_template_reply("投资模拟个股模版")
    assert capital_slice and "## 投资模拟个股" in capital_slice
    assert debug_template_reply("资金模拟个股模版") == capital_slice
    assert debug_template_reply("资金模拟单股模版") == capital_slice
    assert "合计盈亏" in capital_slice
    assert "没有分到钱" in capital_slice
    assert "决策模拟" in capital_slice
    assert "助手不会代做" in capital_slice
    assert "/strategy-design/{key}/decision" in capital_slice
    attr = debug_template_reply("归因模版")
    assert attr and "## 归因报告" in attr
    assert debug_template_reply("归因报告模版") == attr
    assert debug_template_reply("止盈止损对照模版") == attr
    assert "| 取值 | {对照指标} | 相对当前配置 |" in attr
    assert "当前配置" in attr and "#### 结论" in attr
    assert "影响最大参数" in attr
    assert "不是该怎么改仓" in attr
    assert "/strategy-design/{key}/{层路径}" in attr
    rolling = debug_template_reply("滚动模版")
    assert rolling and "## 滚动报告" in rolling
    assert debug_template_reply("滚动报告模版") == rolling
    assert debug_template_reply("滚动对照模版") == rolling
    assert "窗口之间不排名" in rolling
    assert "| 窗口 | 机会数 | 触发股票数 | 时间分散 |" in rolling
    assert "| 窗口 | 最大回撤 | 夏普 | 索提诺 | 卡玛 | 账户收益 |" in rolling
    assert "不能把某一段当成整个策略的结果" in rolling
    assert "/strategy-design/{key}/portfolio" in rolling
    tag_plan = debug_template_reply("标签计划模版")
    assert tag_plan and "## 标签计划" in tag_plan
    assert debug_template_reply("特征标签计划模版") == tag_plan
    assert "会打上的标签" in tag_plan and "时序总览｜按股票｜非时序" in tag_plan
    assert tag_plan.strip().endswith("按计划计算")
    tag_report = debug_template_reply("标签报告模版")
    assert tag_report and "## 特征标签报告" in tag_report
    assert debug_template_reply("特征标签报告模版") == tag_report
    assert "## 特征标签 · 时序总览" in tag_report
    assert "## 特征标签 · 按股票" in tag_report
    assert "## 特征标签 · 非时序" in tag_report
    assert "::bar {取值}" in tag_report
    assert "| 字段 | 值 |" in tag_report
    assert "/advanced/tags" in tag_report
    market = debug_template_reply("读取市场规则模版")
    assert market and "## 市场规则" in market
    assert debug_template_reply("市场规则模版") == market
    assert debug_template_reply("市场规则报告模版") == market
    assert "{market_id}" in market and "费率在这套规则里" in market
    assert "| 费用 | 方向 | 费率 | 最低 |" in market
    assert market.strip().endswith("](/settings/data)")
    assert "按计划新建" not in market
    draft = debug_template_reply("起草市场规则模版")
    assert draft and "## 市场规则计划" in draft
    assert debug_template_reply("市场规则计划模版") == draft
    assert debug_template_reply("新建市场规则模版") == draft
    assert "涨跌停" in draft and "采样分层" in draft
    assert draft.strip().endswith("按计划新建")
    table = debug_template_reply("读取数据表模版")
    assert table and "## 数据表" in table
    assert debug_template_reply("数据表模版") == table
    assert debug_template_reply("数据表报告模版") == table
    assert "{表名}" in table and "| 字段 | 类型 | 可空 | 说明 |" in table
    assert "系统表的结构不要直接改" in table
    assert "按计划新建" not in table
    table_draft = debug_template_reply("起草数据表模版")
    assert table_draft and "## 数据表计划" in table_draft
    assert debug_template_reply("数据表计划模版") == table_draft
    assert debug_template_reply("新建数据表模版") == table_draft
    assert "cust_{种类}_主题" in table_draft
    assert table_draft.strip().endswith("按计划新建")
    contract = debug_template_reply("读取数据契约模版")
    assert contract and "## 数据契约" in contract
    assert debug_template_reply("数据契约模版") == contract
    assert debug_template_reply("数据契约报告模版") == contract
    assert "{key}" in contract and "契约只查已经落地的数据" in contract
    assert contract.strip().endswith("](/advanced/data-contracts)")
    assert "按计划新建" not in contract
    contract_draft = debug_template_reply("起草数据契约模版")
    assert contract_draft and "## 数据契约计划" in contract_draft
    assert debug_template_reply("数据契约计划模版") == contract_draft
    assert debug_template_reply("新建数据契约模版") == contract_draft
    assert "时间字段" in contract_draft and "身份字段" in contract_draft
    assert contract_draft.strip().endswith("按计划新建")


def test_debug_phrase_skips_pipeline(monkeypatch) -> None:
    ProjectContext.debug_on()

    def boom(self, *args, **kwargs):
        raise AssertionError("debug template must not enter the model loop")

    monkeypatch.setattr(RunLoop, "_run_body", boom)
    out = RunLoop(catalog=None).run("扫描结果模版")  # type: ignore[arg-type]
    assert out["catfood_spent"] == 0.0
    assert "扫描报告" in out["reply"]
    assert "{机会总数}" in out["reply"]

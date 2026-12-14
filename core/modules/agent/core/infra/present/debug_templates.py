"""Debug 口令：整句命中才跳过模型，在对话里打出空的显示模版。

只在 debug 打开时生效（``ProjectContext.is_debug()``，或已有的
``NTQ_AGENT_DEBUG`` / lab 开关）。口令是封闭全集，不是意图分类。
格子里只放 ``{字段}``，方便在当前气泡里看样式。
后续加预览，在 ``_PHRASES`` 里登记整句即可。
"""

from __future__ import annotations

import re
from typing import List, Optional, Sequence, Tuple

from core.modules.agent.core.infra.present.present_metrics import PRESENT_METRICS

# 整句 → 预览种类。report 用 PRESENT_METRICS 的 scenario；plan / strategy 单独拼。
_PHRASES: Tuple[Tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"^扫描结果模版$"), "backtest_scan"),
    (re.compile(r"^扫描报告模版$"), "backtest_scan"),
    (re.compile(r"^回测计划模版$"), "plan"),
    (re.compile(r"^策略计划模版$"), "plan"),
    (re.compile(r"^机会盘点计划模版$"), "plan_enum"),
    (re.compile(r"^价格回测计划模版$"), "plan_price"),
    (re.compile(r"^投资模拟计划模版$"), "plan_portfolio"),
    (re.compile(r"^资金模拟计划模版$"), "plan_portfolio"),
    (re.compile(r"^资金回测计划模版$"), "plan_portfolio"),
    (re.compile(r"^机会盘点报告模版$"), "backtest_enum"),
    (re.compile(r"^机会盘点个股模版$"), "enum_slice"),
    (re.compile(r"^机会盘点单股模版$"), "enum_slice"),
    (re.compile(r"^价格回测报告模版$"), "backtest_price"),
    (re.compile(r"^价格回测个股模版$"), "price_slice"),
    (re.compile(r"^价格回测单股模版$"), "price_slice"),
    (re.compile(r"^投资模拟报告模版$"), "backtest_portfolio"),
    (re.compile(r"^投资模拟个股模版$"), "portfolio_slice"),
    (re.compile(r"^投资模拟单股模版$"), "portfolio_slice"),
    (re.compile(r"^资金模拟个股模版$"), "portfolio_slice"),
    (re.compile(r"^资金模拟单股模版$"), "portfolio_slice"),
    (re.compile(r"^策略回测报告模版$"), "strategy_report"),
    (re.compile(r"^归因模版$"), "attribution"),
    (re.compile(r"^归因报告模版$"), "attribution"),
    (re.compile(r"^止盈止损对照模版$"), "attribution"),
    (re.compile(r"^滚动模版$"), "rolling"),
    (re.compile(r"^滚动报告模版$"), "rolling"),
    (re.compile(r"^滚动对照模版$"), "rolling"),
    (re.compile(r"^标签计划模版$"), "tag_plan"),
    (re.compile(r"^特征标签计划模版$"), "tag_plan"),
    (re.compile(r"^标签报告模版$"), "tag_report"),
    (re.compile(r"^特征标签报告模版$"), "tag_report"),
    (re.compile(r"^市场规则模版$"), "market_read"),
    (re.compile(r"^读取市场规则模版$"), "market_read"),
    (re.compile(r"^市场规则报告模版$"), "market_read"),
    (re.compile(r"^市场规则计划模版$"), "market_draft"),
    (re.compile(r"^起草市场规则模版$"), "market_draft"),
    (re.compile(r"^新建市场规则模版$"), "market_draft"),
    (re.compile(r"^数据表模版$"), "table_read"),
    (re.compile(r"^读取数据表模版$"), "table_read"),
    (re.compile(r"^数据表报告模版$"), "table_read"),
    (re.compile(r"^数据表计划模版$"), "table_draft"),
    (re.compile(r"^起草数据表模版$"), "table_draft"),
    (re.compile(r"^新建数据表模版$"), "table_draft"),
    (re.compile(r"^数据契约模版$"), "contract_read"),
    (re.compile(r"^读取数据契约模版$"), "contract_read"),
    (re.compile(r"^数据契约报告模版$"), "contract_read"),
    (re.compile(r"^数据契约计划模版$"), "contract_draft"),
    (re.compile(r"^起草数据契约模版$"), "contract_draft"),
    (re.compile(r"^新建数据契约模版$"), "contract_draft"),
)

def debug_template_reply(text: str) -> Optional[str]:
    """命中则返回可被对话渲染的空模版；未开 debug 或对不上口令则 ``None``。"""
    if not _debug_on():
        return None
    raw = str(text or "").strip()
    if not raw:
        return None
    kind = ""
    for pattern, key in _PHRASES:
        if pattern.fullmatch(raw):
            kind = key
            break
    if not kind:
        return None
    if kind == "plan":
        return _plan_preview()
    if kind == "plan_enum":
        return _enum_plan_preview()
    if kind == "plan_price":
        return _price_plan_preview()
    if kind == "plan_portfolio":
        return _portfolio_plan_preview()
    if kind == "strategy_report":
        return _strategy_report_preview()
    if kind == "backtest_scan":
        return _scan_preview()
    if kind == "backtest_enum":
        return _enum_preview()
    if kind == "enum_slice":
        return _enum_slice_preview()
    if kind == "backtest_price":
        return _price_preview()
    if kind == "price_slice":
        return _price_slice_preview()
    if kind == "backtest_portfolio":
        return _portfolio_preview()
    if kind == "portfolio_slice":
        return _portfolio_slice_preview()
    if kind == "attribution":
        return _attribution_preview()
    if kind == "rolling":
        return _rolling_preview()
    if kind == "tag_plan":
        return _tag_plan_preview()
    if kind == "tag_report":
        return _tag_report_preview()
    if kind == "market_read":
        return _market_read_preview()
    if kind == "market_draft":
        return _market_draft_preview()
    if kind == "table_read":
        return _table_read_preview()
    if kind == "table_draft":
        return _table_draft_preview()
    if kind == "contract_read":
        return _contract_read_preview()
    if kind == "contract_draft":
        return _contract_draft_preview()
    return _report_preview(kind)


def _debug_on() -> bool:
    from core.infra.project_context import ProjectContext

    if ProjectContext.is_debug():
        return True
    try:
        from core.modules.agent.core.infra.lab.chain_log import debug_enabled

        return bool(debug_enabled())
    except Exception:
        return False


def _scan_preview() -> str:
    """空模版预览走「发现了机会」这一支，格子留着。N 为 0 时用另一句、不带表。"""
    return _scan_report(found=True)


def _scan_report(*, found: bool) -> str:
    lines = ["## 扫描报告", ""]
    if not found:
        lines.append("很遗憾，今天没有发现任何满足您的策略的机会。")
        return "\n".join(lines)
    lines.extend([
        "以下是您在{扫描日期}机会扫描的结果，共使用{M}个策略在市场上发现 {N} 个机会",
        "",
        "| 策略名 | 机会总数 |",
        "| --- | --- |",
        "| {策略名} | {机会总数} |",
        "",
        "[到扫描页面查看发现机会的细节](/scan)",
    ])
    return "\n".join(lines)


def _enum_preview(*, title: str = "## 机会盘点报告", brief: bool = False) -> str:
    lead = (
        "一共发现了{机会总数}个机会。"
        if brief
        else "当前策略{策略名}在{股票数}只股票、{开始日期}至{结束日期}中一共发现了{机会总数}个机会。"
    )
    lines = [
        title,
        "",
        "#### 发现机会的能力",
        "",
        lead,
        "",
        "#### 出现机会的股票分布",
        "",
        "{分布结论}",
        "",
        "::bar 出现次数不超过中位数的股票 | 72",
        "::bar 出现次数超过中位数的股票 | 28",
        "",
        "#### 统计结果",
        "",
        "- 约{中位数}的股票出现过机会",
        "- 平均每股约有{每股机会}个机会",
        "- 平均每个机会间隔有{间隔天数}天",
        "",
        "#### 关键发现",
        "",
        "- {大部分｜少数｜没有}股票都能通过当前策略发现机会",
        "- 发现的机会{较为平均地分布在大部分股票中｜集中在极少数的股票里}",
        "- 从时间维度来看，机会分布在{较集中的几个时间段｜较为均匀地分布在时间线上}",
        "",
        "#### 建议",
        "",
        "机会多还是少、集中还是分散，是在说明这套策略适合用在什么场景，并不能证明信号无效或者不好。",
        "",
        "[查看机会盘点详细报告](/strategy-design/{key}/enum)",
    ]
    return "\n".join(lines)


def _price_preview(*, title: str = "## 价格回测报告", brief: bool = False) -> str:
    lead = (
        "一共做了{交易笔数}笔交易，年化{年化收益}，胜率{胜率}。"
        if brief
        else "当前策略{策略名}在{股票数}只参与回测的股票、{开始日期}至{结束日期}中，一共做了{交易笔数}笔交易，年化{年化收益}，胜率{胜率}。"
    )
    lines = [
        title,
        "",
        "#### 信号质量",
        "",
        lead,
        "",
        "#### 盈亏长什么样",
        "",
        "{盈亏结论}",
        "",
        "::bar 赚的交易 | 55",
        "::bar 亏的交易 | 45",
        "",
        "#### 统计结果",
        "",
        "- 平均每笔大约{平均每笔}",
        "- 平均持有{平均持仓}天",
        "- 盈亏中位数{盈亏中位数}，较差的一端{较差端}，较好的一端{较好端}",
        "",
        "#### 关键发现",
        "",
        "- 这段回测整体{偏强｜一般｜偏弱｜这段没赚到}",
        "- 赚钱的交易{占多数｜和亏的差不多｜占少数}",
        "- 持仓偏{超短｜短｜中｜长}",
        "",
        "#### 说明",
        "",
        "这一步是全市场所有参与回测的股票各自测出来的结果，只能说明信号的基本质量。",
        "",
        "[查看价格回测详细报告](/strategy-design/{key}/price)",
    ]
    return "\n".join(lines)


def _portfolio_preview(*, title: str = "## 投资模拟报告", brief: bool = False) -> str:
    lead = (
        "用{初始资金}做本金，按当前的选股方式模拟，期末权益{期末权益}，总收益{总收益}，最大回撤{最大回撤}。"
        if brief
        else "用{初始资金}做本金，在{开始日期}至{结束日期}里按当前的选股方式模拟，期末权益{期末权益}，总收益{总收益}，最大回撤{最大回撤}。"
    )
    lines = [
        title,
        "",
        "#### 这笔钱的结果",
        "",
        lead,
        "",
        "#### 钱是怎么用的",
        "",
        "- 资金利用率{资金利用率}",
        "- 平均同时持有{平均持仓数}只",
        "- 成交{成交笔数}笔，胜率{胜率}",
        "",
        "#### 关键发现",
        "",
        "- 对照价格回测里全部股票的平均结果，这笔资金模拟{赚了｜大致持平｜亏了}",
        "- 资金{经常闲着｜大部分时间都在场里}",
        "- 回撤{还能接受｜比较刺眼}",
        "",
        "#### 说明",
        "",
        "资金模拟是在钱有限、不能每个机会都买的情况下，看这种选择方式能不能抓住策略里收益较高的那一部分。换一种选机会的方式，结果会差很多。",
        "",
        "机会多还是少、赚还是亏，说的是这套资金管理适不适合这些信号，并不能证明信号本身无效或者不好。",
        "",
        "如果想改选择规则，可以调试资金管理逻辑。如果想亲自决定每一笔买不买、买多少，可以进入决策模拟：它给你同样的资金，机会来了由你自己拍板。这一步助手不会代做。",
        "",
        "[查看投资模拟详细报告](/strategy-design/{key}/portfolio)",
        "",
        "[调试资金管理](/strategy-design/{key}/portfolio)",
        "",
        "[进入决策模拟](/strategy-design/{key}/decision)",
    ]
    return "\n".join(lines)


def _slice_head(title: str, lead: str) -> List[str]:
    return [
        f"## {title}",
        "",
        "策略名：{策略名}，唯一标识：{key}",
        "",
        lead,
        "",
    ]


def _enum_slice_preview() -> str:
    """点名的一只或几只，不是全样本。表里一行一只，没有机会也留一行。"""
    lines = _slice_head(
        "机会盘点个股",
        "以下是您点名的 {股票数} 只股票在 {开始日期} 至 {结束日期} 里的机会，不是全部样本。",
    )
    lines.extend([
        "| 代码 | 名称 | 机会数 | 完成率 | 平均间隔 |",
        "| --- | --- | --- | --- | --- |",
        "| {代码} | {名称} | {机会数} | {完成率} | {间隔天数} |",
        "| {代码} | {名称} | {机会数} | {完成率} | {间隔天数} |",
        "",
        "#### 这几只合在一起",
        "",
        "- 一共 {机会总数} 个机会",
        "- {有机会只数} 只出现过机会，{没有机会只数} 只这段没有",
        "",
        "#### 说明",
        "",
        "只看您点名的这些股票。机会数为 0，表示这段里策略没有在它身上发现机会。",
        "",
        "[查看机会盘点详细报告](/strategy-design/{key}/enum)",
    ])
    return "\n".join(lines)


def _price_slice_preview() -> str:
    """点名股票各自的单笔价格结果。"""
    lines = _slice_head(
        "价格回测个股",
        "以下是您点名的 {股票数} 只股票在 {开始日期} 至 {结束日期} 里各自的价格结果，不是全部样本。",
    )
    lines.extend([
        "| 代码 | 名称 | 交易笔数 | 平均每笔 | 胜率 | 平均持有 | 到期占比 |",
        "| --- | --- | --- | --- | --- | --- | --- |",
        "| {代码} | {名称} | {交易笔数} | {平均每笔} | {胜率} | {平均持仓} | {到期占比} |",
        "| {代码} | {名称} | {交易笔数} | {平均每笔} | {胜率} | {平均持仓} | {到期占比} |",
        "",
        "#### 这几只合在一起",
        "",
        "- 一共 {交易笔数} 笔",
        "- 这几只放在一起 {偏强｜一般｜偏弱｜这段没赚到}",
        "",
        "#### 说明",
        "",
        "这是这几只股票各自算出来的单笔结果，只能说明信号在它们身上的基本质量。交易笔数为 0，表示这段没有形成可算盈亏的交易。",
        "",
        "[查看价格回测详细报告](/strategy-design/{key}/price)",
    ])
    return "\n".join(lines)


def _portfolio_slice_preview() -> str:
    """点名股票在资金模拟里实际分到的钱，不是全账户。"""
    lines = _slice_head(
        "投资模拟个股",
        "以下是您点名的 {股票数} 只股票在 {开始日期} 至 {结束日期} 的资金模拟里实际分到的结果，不是全部账户。",
    )
    lines.extend([
        "| 代码 | 名称 | 成交笔数 | 盈亏 | 胜率 |",
        "| --- | --- | --- | --- | --- |",
        "| {代码} | {名称} | {成交笔数} | {盈亏} | {胜率} |",
        "| {代码} | {名称} | {成交笔数} | {盈亏} | {胜率} |",
        "",
        "#### 这几只合在一起",
        "",
        "- 合计盈亏 {合计盈亏}",
        "- 对照这几只在价格回测里的平均结果，资金实际分到它们身上后 {赚了｜大致持平｜亏了}",
        "- {分到钱的只数} 只成交过，{没分到的只数} 只没有分到钱",
        "",
        "#### 说明",
        "",
        "成交为 0，表示钱有限时这只没有被买到，不是它没有信号。",
        "",
        "如果想亲自决定每一笔买不买、买多少，可以进入决策模拟：它用的是同一套资金和全部机会，由您自己拍板。这一步助手不会代做。",
        "",
        "[查看投资模拟详细报告](/strategy-design/{key}/portfolio)",
        "",
        "[进入决策模拟](/strategy-design/{key}/decision)",
    ])
    return "\n".join(lines)


def _attribution_preview() -> str:
    """一次只改一个参数，表里对照取值和当前配置的差。"""
    lines = [
        "## 归因报告",
        "",
        "策略名：{策略名}，唯一标识：{key}",
        "",
        "这一层是 {机会盘点｜价格回测｜投资模拟}。每次只改一个参数，其余保持当前配置。",
        "",
        "#### {参数名}",
        "",
        "对照的是 {对照指标}",
        "",
        "| 取值 | {对照指标} | 相对当前配置 |",
        "| --- | --- | --- |",
        "| {取值}（当前） | {结果} | 当前配置 |",
        "| {取值} | {结果} | {变化} |",
        "| {取值} | {结果} | {变化} |",
        "",
        "最好 {较优取值}，最差 {较差取值}。取值变大时，{对照指标}{大致升高｜大致降低｜几乎不变｜看不出单调关系}。",
        "",
        "#### {参数名}",
        "",
        "对照的是 {对照指标}",
        "",
        "| 取值 | {对照指标} | 相对当前配置 |",
        "| --- | --- | --- |",
        "| {取值}（当前） | {结果} | 当前配置 |",
        "| {取值} | {结果} | {变化} |",
        "| {取值} | {结果} | {变化} |",
        "",
        "最好 {较优取值}，最差 {较差取值}。取值变大时，{对照指标}{大致升高｜大致降低｜几乎不变｜看不出单调关系}。",
        "",
        "#### 结论",
        "",
        "- 改 {影响最大参数} 时，「{主指标}」差得最多，高低相差 {差异}，影响{大｜中｜小}",
        "- 样本内较好的取值约 {较优取值}（{较优结果}）",
        "- 这是这段历史里、其余设置不动时的对照。较好取值不是该怎么改仓，也不能证明信号无效或者不好。",
        "",
        "[查看归因详细报告](/strategy-design/{key}/{层路径})",
    ]
    return "\n".join(lines)


def _rolling_preview() -> str:
    """基准在前，后面各段相对基准的差。窗口之间不排名。"""
    lines = [
        "## 滚动报告",
        "",
        "策略名：{策略名}，唯一标识：{key}",
        "",
        "基准是 {开始日期} 至 {结束日期}，主版本 {版本}，后面 {窗口数} 段窗口。括号里是相对基准的差。账户收益只写这段自己的数。窗口之间不排名。",
        "",
        "#### 各段时间",
        "",
        "| 窗口 | 版本 | 长度（天） | 与基准重叠（天） |",
        "| --- | --- | --- | --- |",
        "| 基准 | {版本} | {天数} | — |",
        "| {窗口名} | {版本} | {天数} | {重叠天数} |",
        "| {窗口名} | {版本} | {天数} | {重叠天数} |",
        "",
        "#### 机会盘点",
        "",
        "| 窗口 | 机会数 | 触发股票数 | 时间分散 |",
        "| --- | --- | --- | --- |",
        "| 基准 | {机会数} | {触发股票} | {时间分散} |",
        "| {窗口名} | {机会数}（{变化}） | {触发股票}（{变化}） | {时间分散}（{变化}） |",
        "| {窗口名} | {机会数}（{变化}） | {触发股票}（{变化}） | {时间分散}（{变化}） |",
        "",
        "{窗口名} 时间分散：{分散结论}",
        "",
        "#### 价格",
        "",
        "| 窗口 | 胜率 | 平均收益率 | 前5笔利润占比 |",
        "| --- | --- | --- | --- |",
        "| 基准 | {胜率} | {平均收益率} | {利润占比} |",
        "| {窗口名} | {胜率}（{变化}） | {平均收益率}（{变化}） | {利润占比}（{变化}） |",
        "| {窗口名} | {胜率}（{变化}） | {平均收益率}（{变化}） | {利润占比}（{变化}） |",
        "",
        "#### 投资模拟",
        "",
        "| 窗口 | 最大回撤 | 夏普 | 索提诺 | 卡玛 | 账户收益 |",
        "| --- | --- | --- | --- | --- | --- |",
        "| 基准 | {最大回撤} | {夏普} | {索提诺} | {卡玛} | {账户收益} |",
        "| {窗口名} | {最大回撤}（{变化}） | {夏普}（{变化}） | {索提诺}（{变化}） | {卡玛}（{变化}） | {账户收益} |",
        "| {窗口名} | {最大回撤}（{变化}） | {夏普}（{变化}） | {索提诺}（{变化}） | {卡玛}（{变化}） | {账户收益} |",
        "",
        "#### 结论",
        "",
        "- 相对基准这段，各窗口{大致接近｜有的更高｜有的更低}",
        "- 窗口之间不排名。某一段更高或更低，只说明那段行情里的表现",
        "- 和基准重叠的日子会被两段都算到。不能把某一段当成整个策略的结果，也不能证明信号无效或者不好。",
        "",
        "[查看滚动对照详细报告](/strategy-design/{key}/portfolio)",
    ]
    return "\n".join(lines)


def _tag_plan_preview() -> str:
    """标签计算计划。呈现方式由数据决定：时序总览、按股票，或非时序快照。"""
    lines = [
        "## 标签计划",
        "",
        "以下是为您草拟的{标签名}标签的计算计划",
        "",
        "标签名：{标签名}，唯一标识：{key}",
        "",
        "#### 会打上的标签",
        "",
        "- {标签}",
        "- {标签}",
        "",
        "#### 计算逻辑",
        "",
        "- {逻辑}",
        "",
        "#### 使用数据",
        "",
        "- {数据}",
        "",
        "#### 计算区间",
        "",
        "{开始日期} 至 {结束日期}",
        "",
        "#### 怎么算",
        "",
        "- 呈现 {时序总览｜按股票｜非时序}",
        "- 更新 {增量｜整段重算}",
        "",
        "#### 核心参数",
        "",
        "- {参数名} {参数值}",
        "",
    ]
    lines.extend(_plan_close("按计划计算"))
    return "\n".join(lines)


def _tag_report_preview() -> str:
    """三种可视化和标签页一致。调试预览都打出，正式回复只留对应的一种。"""
    meta = "\n".join([
        "## 特征标签报告",
        "",
        "标签名：{标签名}，唯一标识：{key}",
        "",
        "计算区间 {开始日期} 至 {结束日期}。这次是 {时序总览｜按股票｜非时序}。下面三种形状都在，正式回复只留对应的那一块。",
        "",
        "[到标签页面查看可视化](/advanced/tags)",
    ])
    gantt = "\n".join([
        "## 特征标签 · 时序总览",
        "",
        "纵轴是标签，横轴是时间。一段接到下一次变化，最后一段延伸到 {截止日期}。",
        "",
        "| 标签 | 开始 | 结束 | 取值 |",
        "| --- | --- | --- | --- |",
        "| {标签} | {开始日期} | {结束日期} | {取值} |",
        "| {标签} | {开始日期} | {结束日期} | {取值} |",
    ])
    per_entity = "\n".join([
        "## 特征标签 · 按股票",
        "",
        "各取值现在落在多少只股票上。",
        "",
        "::bar {取值} | 62",
        "::bar {取值} | 38",
        "",
        "| 代码 | 名称 | 当前标签 | 最近变化日 |",
        "| --- | --- | --- | --- |",
        "| {代码} | {名称} | {取值} | {变化日} |",
        "| {代码} | {名称} | {取值} | {变化日} |",
        "",
        "点一只可以在标签页看它随时间怎么变。",
    ])
    snapshot = "\n".join([
        "## 特征标签 · 非时序",
        "",
        "当前快照，没有时间轴。数量、类别、字段三种里，正式回复只留这个标签实际的那一种。",
        "",
        "#### 数量看板",
        "",
        "| 名称 | 数量 | 占比 | 范围 | 样例 |",
        "| --- | --- | --- | --- | --- |",
        "| {名称} | {数量} | {占比} | {范围} | {样例} |",
        "| {名称} | {数量} | {占比} | {范围} | {样例} |",
        "",
        "#### 类别",
        "",
        "| 类别 | 数量 | 说明 | 样例 |",
        "| --- | --- | --- | --- |",
        "| {类别} | {数量} | {说明} | {样例} |",
        "| {类别} | {数量} | {说明} | {样例} |",
        "",
        "#### 字段",
        "",
        "| 字段 | 值 |",
        "| --- | --- |",
        "| {字段} | {值} |",
        "| {字段} | {值} |",
    ])
    return "\n\n".join([meta, gantt, per_entity, snapshot])


def _market_rule_body() -> List[str]:
    """读取和起草共用同一套字段。费率只在市场规则里。"""
    return [
        "#### 市场",
        "",
        "地区 {地区}，货币 {货币}，日历 {日历}，时区 {时区}",
        "",
        "涨跌颜色 {红涨｜绿涨}，一年约 {交易日数} 个交易日",
        "",
        "#### 交易",
        "",
        "- 卖出 T+{卖出限制}，交收 T+{交收}",
        "- 做空 {允许｜不允许}",
        "- 最低成交额 {最低成交额}",
        "",
        "#### 交易时段",
        "",
        "| 开始 | 结束 |",
        "| --- | --- |",
        "| {开盘} | {收盘} |",
        "| {开盘} | {收盘} |",
        "",
        "#### 涨跌停",
        "",
        "默认幅度 {涨跌幅}。涨停 {不能买｜可以买}，跌停 {不能卖｜可以卖}。",
        "",
        "| 板块 | 怎么认 | 幅度 |",
        "| --- | --- | --- |",
        "| {板块} | {代码规则} | {幅度} |",
        "| {板块} | {代码规则} | {幅度} |",
        "",
        "#### 手数",
        "",
        "默认最少 {最小手数}，之后按 {步进} 递增。",
        "",
        "| 板块 | 怎么认 | 最少 | 步进 |",
        "| --- | --- | --- | --- |",
        "| {板块} | {代码规则} | {最少} | {步进} |",
        "",
        "#### 费用",
        "",
        "费率在这套规则里，不写在策略设置里。",
        "",
        "| 费用 | 方向 | 费率 | 最低 |",
        "| --- | --- | --- | --- |",
        "| {费用} | {买卖｜仅买入｜仅卖出} | {费率} | {最低} |",
        "| {费用} | {买卖｜仅买入｜仅卖出} | {费率} | {最低} |",
        "",
        "#### 采样分层",
        "",
        "| 分层 | 怎么认 |",
        "| --- | --- |",
        "| {分层} | {代码规则} |",
        "| {分层} | {代码规则} |",
    ]


def _market_read_preview() -> str:
    lines = [
        "## 市场规则",
        "",
        "以下是 {名称} 的现行规则",
        "",
        "名称：{名称}，唯一标识：{market_id}",
        "",
        "{说明}",
        "",
    ]
    lines.extend(_market_rule_body())
    lines.extend([
        "",
        "[到数据范围查看](/settings/data)",
    ])
    return "\n".join(lines)


def _market_draft_preview() -> str:
    lines = [
        "## 市场规则计划",
        "",
        "以下是为您草拟的{名称}市场规则",
        "",
        "名称：{名称}，唯一标识：{market_id}",
        "",
        "{说明}",
        "",
    ]
    lines.extend(_market_rule_body())
    lines.append("")
    lines.extend(_plan_close("按计划新建"))
    return "\n".join(lines)


def _table_fields() -> List[str]:
    return [
        "#### 字段",
        "",
        "| 字段 | 类型 | 可空 | 说明 |",
        "| --- | --- | --- | --- |",
        "| {字段} | {类型} | {是｜否} | {说明} |",
        "| {字段} | {类型} | {是｜否} | {说明} |",
    ]


def _table_read_preview() -> str:
    lines = [
        "## 数据表",
        "",
        "以下是 {表名} 的现行结构",
        "",
        "表名：{表名}，属主 {系统｜用户}",
        "",
        "种类 {数据｜对照｜缓存｜临时｜元数据}，主键 {主键}",
        "",
    ]
    lines.extend(_table_fields())
    lines.extend([
        "",
        "系统表的结构不要直接改。用户表名是 cust_ 开头，定义在自定义模块里。",
    ])
    return "\n".join(lines)


def _table_draft_preview() -> str:
    lines = [
        "## 数据表计划",
        "",
        "以下是为您草拟的{表名}",
        "",
        "表名须是 cust_{种类}_主题。种类 {数据｜对照｜缓存｜临时｜元数据}，主键 {主键}",
        "",
    ]
    lines.extend(_table_fields())
    lines.append("")
    lines.extend(_plan_close("按计划新建"))
    return "\n".join(lines)


def _contract_body() -> List[str]:
    return [
        "时序 {是｜否}，按实体 {是｜否}",
        "",
        "{说明}",
        "",
        "#### 怎么取",
        "",
        "- 时间字段 {时间字段}。不是时序就没有这一项",
        "- 按实体时，名单来自 {实体清单}，行里的身份字段是 {身份字段}",
        "- 同一实体里不重复的键 {唯一键}",
        "",
        "契约只查已经落地的数据。底下的表是空的，要先更新数据源。",
    ]


def _contract_read_preview() -> str:
    lines = [
        "## 数据契约",
        "",
        "以下是 {名称} 的现行契约",
        "",
        "名称：{名称}，唯一标识：{key}",
        "",
        "来源 {系统｜自定义}",
        "",
    ]
    lines.extend(_contract_body())
    lines.extend([
        "",
        "[到数据契约页面查看](/advanced/data-contracts)",
    ])
    return "\n".join(lines)


def _contract_draft_preview() -> str:
    lines = [
        "## 数据契约计划",
        "",
        "以下是为您草拟的{名称}数据契约",
        "",
        "名称：{名称}，唯一标识：{key}",
        "",
        "范围 {全局｜按实体}",
        "",
    ]
    lines.extend(_contract_body())
    lines.append("")
    lines.extend(_plan_close("按计划新建"))
    return "\n".join(lines)


def _report_preview(scenario: str) -> str:
    spec = PRESENT_METRICS.get(scenario)
    if not spec:
        return ""
    return _section(str(spec["h2"]), spec["highlight"]).strip()


def _strategy_report_preview() -> str:
    """一次 simulate 的三层结果。共用策略信息，层与层之间不再互相引导。"""
    meta = "\n".join([
        "## 策略回测报告",
        "",
        "策略名：{策略名}，唯一标识：{key}",
        "",
        "回测时间段：{开始日期} 至 {结束日期}",
        "",
        "参与股票：{股票数}",
    ])
    layers = [
        _enum_preview(title="## 机会盘点结果", brief=True),
        _price_preview(title="## 价格回测结果", brief=True),
        _portfolio_preview(title="## 资金模拟", brief=True),
    ]
    return "\n\n".join([meta, *layers])


def _section(title: str, metrics: Sequence[dict]) -> str:
    lines = [
        f"## {title}",
        "",
        "#### 一句话总览",
        "",
        "> 结论：{一句话}",
        "",
        "#### 关键结果",
        "",
        "```metrics",
    ]
    for metric in metrics:
        label = str(metric.get("label") or metric.get("key") or "").strip()
        key = str(metric.get("key") or "").strip()
        hint = str(metric.get("hint") or "").strip()
        if not label or not key:
            continue
        row = f"{label} | {{{key}}}"
        if hint:
            row = f"{row} | {hint}"
        lines.append(row)
    lines.extend([
        "```",
        "",
        "#### 推论",
        "",
        "1. {确定能说的}",
        "2. {可能的原因}",
        "3. {下一步}",
        "",
    ])
    return "\n".join(lines)


def _plan_head(title: str, lead: str) -> List[str]:
    return [
        f"## {title}",
        "",
        lead,
        "",
        "策略名：{策略名}，唯一标识：{key}",
        "",
        "#### 回测时间段",
        "",
        "{开始日期} 至 {结束日期}",
        "",
    ]


def _plan_close(action: str) -> List[str]:
    return [
        "如果您觉得可以请告诉我执行，如果您还需要改什么地方，请告诉我位置和您想改的值。",
        "",
        "[下一步]",
        action,
    ]


def _enum_plan_preview() -> str:
    """机会盘点这一步改的是信号本身和出场目标。"""
    lines = _plan_head(
        "机会盘点计划",
        "以下是为您草拟的{策略名}机会盘点计划",
    )
    lines.extend([
        "#### 入场条件",
        "",
        "- {入场条件}",
        "- {入场条件}",
        "",
        "#### 核心参数",
        "",
        "- {参数名} {参数值}",
        "- {参数名} {参数值}",
        "",
        "#### 策略目标",
        "",
        "止盈",
        "- {止盈}",
        "- {止盈}",
        "",
        "止损",
        "- {止损}",
        "- {止损}",
        "",
        "最长持有 {持有天数} 个交易日｜自然日",
        "",
        "#### 目标股票",
        "",
        "- {全市场} ｜ {采样} ｜ {板块}",
        "",
        "#### 使用数据",
        "",
        "- {数据}（含指标）",
        "- {数据}",
        "",
        "#### 使用标签",
        "",
        "- {标签}",
        "",
        "#### 进场限制",
        "",
        "- {不投资ST}",
        "",
    ])
    lines.extend(_plan_close("执行机会盘点"))
    return "\n".join(lines)


def _price_plan_preview() -> str:
    """价格回测没有单独的筛选表。多出来的是把挨着的信号并成一笔，以及按什么价成交。"""
    lines = _plan_head(
        "价格回测计划",
        "以下是为您草拟的{策略名}价格回测计划",
    )
    lines.extend([
        "#### 信号合并",
        "",
        "相邻 {合并间隔} 根 K 线内的信号并成一笔",
        "",
        "#### 出场目标",
        "",
        "止盈",
        "- {止盈}",
        "- {止盈}",
        "",
        "止损",
        "- {止损}",
        "- {止损}",
        "",
        "最长持有 {持有天数} 个交易日｜自然日",
        "",
        "#### 成交假设",
        "",
        "- 假设模板 {成交假设}",
        "- 进场价 {进场价}",
        "- 出场价 {出场价}",
        "- 进场滑点 {进场滑点}，出场滑点 {出场滑点}",
        "",
    ])
    lines.extend(_plan_close("执行价格回测"))
    return "\n".join(lines)


def _portfolio_plan_preview() -> str:
    """投资模拟这一步只定本金，以及钱不够时怎么挑机会。"""
    lines = _plan_head(
        "投资模拟计划",
        "以下是为您草拟的{策略名}投资模拟计划",
    )
    lines.extend([
        "#### 资金",
        "",
        "- 初始资金 {初始资金}",
        "",
        "#### 怎么把钱分给机会",
        "",
        "- 分配方式 {等额资金｜等额股数｜凯利公式｜自定义}",
        "- 最多同时持有 {最大持股数} 只",
        "- 单只不超过账户的 {单票权重}",
        "- 买不起整手时 {跳过｜尽量买}",
        "",
    ])
    lines.extend(_plan_close("执行投资模拟"))
    return "\n".join(lines)


def _plan_preview() -> str:
    lines: List[str] = [
        "## 策略计划",
        "",
        "以下是为您草拟的{策略名}策略的执行计划",
        "",
        "策略名：{策略名}，唯一标识：{key}",
        "",
        "#### 入场条件",
        "",
        "- {入场条件}",
        "- {入场条件}",
        "",
        "#### 目标股票",
        "",
        "- {全市场} ｜ {采样} ｜ {板块}",
        "",
        "#### 回测时间段",
        "",
        "{开始日期} 至 {结束日期}",
        "",
        "#### 策略目标",
        "",
        "止盈：",
        "- {止盈}",
        "- {止盈}",
        "",
        "止损：",
        "- {止损}",
        "- {止损}",
        "",
        "最长持有时间：{持有天数}个交易日｜自然日",
        "",
        "#### 使用数据",
        "",
        "- {数据}（含指标）",
        "- {数据}",
        "",
        "#### 使用标签",
        "",
        "- {标签}",
        "",
        "#### 资金设置",
        "",
        "- 初始资金 {初始资金}",
        "- 选股方式 {选股方式}",
        "",
        "#### 风险管理",
        "",
        "- {不投资ST}",
        "- 股票变成ST立刻清仓",
        "",
        "如果您觉得可以请告诉我执行，如果您还需要改什么地方，请告诉我位置和您想改的值。",
        "",
        "[下一步]",
        "按照计划执行",
    ]
    return "\n".join(lines)

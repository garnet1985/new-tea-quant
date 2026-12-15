"""Present 指标优先级 SSOT（RD1）。

与 ``read_report``（kind=execution / scan）摘要字段对齐：
默认只亮 ``highlight``；其余进「若你想看更多」；禁止向模型要摘要里没有的键。
"""

from __future__ import annotations

from typing import Dict, List, Tuple, TypedDict


class MetricSpec(TypedDict):
    key: str
    label: str
    hint: str


class ScenarioMetrics(TypedDict):
    h2: str
    highlight: List[MetricSpec]
    more: List[MetricSpec]
    require_metrics: bool
    require_conclusion_quote: bool


def _m(key: str, label: str, hint: str = "") -> MetricSpec:
    return {"key": key, "label": label, "hint": hint}


# scenario → 默认亮 / 可省略；key 必须 ⊆ 对应工具摘要字段
PRESENT_METRICS: Dict[str, ScenarioMetrics] = {
    "backtest_price": {
        "h2": "价格回测",
        "highlight": [
            _m("annual_return", "年化收益", "摘要多为小数，展示换成百分数"),
            _m("total_profit", "累计盈亏", "绝对金额；没有就省略"),
            _m("win_rate", "胜率", "已是百分数"),
            _m("avg_roi", "平均每笔", "小数→百分数；白话半句"),
            _m("avg_duration_in_days", "平均持仓", "天；可附超短/短/中等风格"),
            _m("total_investments", "交易笔数", ""),
        ],
        "more": [
            _m(
                "annual_return_in_trading_days",
                "交易日年化",
                "分母是含两端的开市日；自然日持有是日期相减，同一天买卖前者为 1、后者为 0",
            ),
            _m("avg_profit_per_investment", "平均每笔盈亏额", ""),
            _m("total_win_investments", "盈利笔数", ""),
            _m("total_loss_investments", "亏损笔数", ""),
            _m("roi_p50", "盈亏中位数", "有分位数才写"),
            _m("roi_p10", "盈亏较差端", ""),
            _m("roi_p90", "盈亏较好端", ""),
            _m("completion_rate", "完成率", ""),
        ],
        "require_metrics": True,
        "require_conclusion_quote": True,
    },
    "backtest_enum": {
        "h2": "机会盘点",
        "highlight": [
            _m("total_opportunities", "机会总数", ""),
            _m("trigger_stocks", "涉及股票", "可与 total_stocks 合写为 a / b"),
            _m("total_stocks", "股票池", ""),
            _m("trigger_ratio", "触发比例", "百分数或小数，说成人话"),
        ],
        "more": [
            _m("avg_per_stock", "每股平均机会", ""),
            _m("dispersion_conclusion", "集中度结论", "白话一句"),
            _m("mean_gap", "机会间隔", ""),
            _m("mean_duration", "机会持续", ""),
            _m("unfinished_count", "未完成数", "期末仍持仓，不计入胜率"),
        ],
        "require_metrics": True,
        "require_conclusion_quote": True,
    },
    "backtest_portfolio": {
        "h2": "资金模拟",
        "highlight": [
            _m("total_return", "总收益", ""),
            _m("max_drawdown", "最大回撤", ""),
            _m("win_rate", "胜率", ""),
            _m("sharpe_ratio", "夏普", "收益相对波动是否划算"),
        ],
        "more": [
            _m("calmar_ratio", "卡玛", ""),
            _m("sortino_ratio", "索提诺", ""),
            _m("capital_utilization_ratio_pct", "资金利用率", ""),
            _m("average_open_positions", "平均持仓数", ""),
            _m("max_drawdown_duration_days", "最长回撤天数", ""),
            _m("total_trades", "成交笔数", ""),
            _m("initial_capital", "模拟本金", ""),
            _m("final_total_equity", "期末权益", ""),
        ],
        "require_metrics": True,
        "require_conclusion_quote": True,
    },
    "backtest_scan": {
        "h2": "今日扫描",
        "highlight": [
            _m("date", "扫描日期", "YYYYMMDD"),
            _m("total_opportunities", "机会总数", ""),
            _m("hit_stocks", "命中股票", "可与 universe 合写"),
            _m("universe", "股票池", ""),
            _m("at_limit_up_count", "涨停附近", "有才写"),
        ],
        "more": [],
        "require_metrics": True,
        "require_conclusion_quote": True,
    },
    "backtest_attribution": {
        "h2": "止盈止损对照",
        "highlight": [
            _m("headline", "对照结论", "压缩成白话一句"),
            _m("sensitivity_rank", "影响最大设定", "只取前 1～2 名白话名"),
        ],
        "more": [
            _m("sections", "分块结论", "每块一句，不贴 JSON"),
            _m("scope_note", "对照范围", ""),
            _m("analysis_mode", "对照方式", "勿写英文裸词"),
        ],
        "require_metrics": True,
        "require_conclusion_quote": True,
    },
}


def scenario_layout(scenario: str) -> ScenarioMetrics | None:
    return PRESENT_METRICS.get(str(scenario or "").strip())


def highlight_keys(scenario: str) -> Tuple[str, ...]:
    spec = scenario_layout(scenario)
    if not spec:
        return ()
    return tuple(m["key"] for m in spec["highlight"])


def more_keys(scenario: str) -> Tuple[str, ...]:
    spec = scenario_layout(scenario)
    if not spec:
        return ()
    return tuple(m["key"] for m in spec["more"])


def metrics_prompt_blurb(scenario: str) -> str:
    """塞进 tool note / worker：默认亮哪些中文名。"""
    spec = scenario_layout(scenario)
    if not spec:
        return ""
    labels = "、".join(m["label"] for m in spec["highlight"])
    more = "、".join(m["label"] for m in spec["more"])
    bit = f"默认只亮：{labels}。"
    if more:
        bit += f" 其余（{more}）仅用户追问或结论已强调时写。"
    return bit


def allowed_summary_keys(scenario: str) -> frozenset[str]:
    return frozenset(highlight_keys(scenario) + more_keys(scenario))

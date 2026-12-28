"""扫描报告和数据表：用工具结果填卡，不再改写。"""

from __future__ import annotations

from core.modules.agent.core.infra.present.fill_cards import card_facts, fill_display_card
from core.modules.agent.core.infra.present.finalize import (
    PRODUCT_DISCLAIMER,
    present_outcome,
)
from core.modules.agent.core.infra.present.present import record_tool_seen


def test_record_tool_seen_keeps_scan_and_table_facts() -> None:
    seen: list = []
    record_tool_seen(
        seen,
        "read_report",
        {
            "ok": True,
            "kind": "scan",
            "key": "dual_ma",
            "display_name": "双均线",
            "date": "20261208",
            "total_opportunities": 3,
            "opportunities": [{"code": "600000"}],
        },
    )
    record_tool_seen(
        seen,
        "describe_data_table",
        {
            "ok": True,
            "table_name": "cust_data_notes",
            "owner": "cust",
            "kind": "data",
            "primary_key": "id",
            "fields": [
                {"name": "id", "type": "varchar", "nullable": False, "description": "主键"},
            ],
        },
    )
    record_tool_seen(seen, "read_report", {"ok": True, "kind": "execution", "layer": "price"})
    assert seen[0]["facts"]["card"] == "scan"
    assert "opportunities" not in seen[0]["facts"]
    assert seen[1]["facts"]["table_name"] == "cust_data_notes"
    assert "facts" not in seen[2]


def test_scan_card_fills_one_strategy_and_skips_rewrite(monkeypatch) -> None:
    def boom(**_kwargs):
        raise AssertionError("filled card must not call present")

    monkeypatch.setattr(
        "core.modules.agent.core.infra.present.finalize.run_present",
        boom,
    )
    out = present_outcome(
        "看看扫描",
        {
            "reply": "模型随便写的",
            "tools_seen": [
                {
                    "tool": "read_report",
                    "ok": True,
                    "kind": "scan",
                    "facts": card_facts(
                        "read_report",
                        {
                            "ok": True,
                            "kind": "scan",
                            "key": "dual_ma",
                            "display_name": "双均线",
                            "date": "20261208",
                            "total_opportunities": 4,
                        },
                    ),
                }
            ],
        },
        provider_id="ntq",
    )
    assert "20261208" in out
    assert "1个策略" in out or "1 个策略" in out or "使用1个策略" in out
    assert "| 双均线 | 4 |" in out
    assert "模型随便写的" not in out
    assert out.endswith(PRODUCT_DISCLAIMER)
    assert "[下一步]" not in out


def test_scan_card_zero_has_no_table(monkeypatch) -> None:
    monkeypatch.setattr(
        "core.modules.agent.core.infra.present.finalize.run_present",
        lambda **_kwargs: "不该出现",
    )
    text, kind = fill_display_card(
        [
            {
                "tool": "read_report",
                "ok": True,
                "facts": {
                    "card": "scan",
                    "date": "20261208",
                    "key": "dual_ma",
                    "display_name": "双均线",
                    "total_opportunities": 0,
                },
            }
        ]
    )
    assert kind == "scan"
    assert "很遗憾" in text
    assert "| 策略名 |" not in text


def test_table_card_fills_fields_and_skips_disclaimer(monkeypatch) -> None:
    monkeypatch.setattr(
        "core.modules.agent.core.infra.present.finalize.run_present",
        lambda **_kwargs: "不该出现",
    )
    out = present_outcome(
        "这张表什么样",
        {
            "reply": "模型随便写的",
            "tools_seen": [
                {
                    "tool": "describe_data_table",
                    "ok": True,
                    "facts": card_facts(
                        "describe_data_table",
                        {
                            "ok": True,
                            "table_name": "sys_data_stock_list",
                            "owner": "sys",
                            "kind": "data",
                            "primary_key": "id",
                            "fields": [
                                {
                                    "name": "id",
                                    "type": "varchar",
                                    "nullable": False,
                                    "description": "主键",
                                },
                                {
                                    "name": "note",
                                    "type": "text",
                                    "nullable": True,
                                    "description": "",
                                },
                            ],
                        },
                    ),
                }
            ],
        },
        provider_id="ntq",
    )
    assert "sys_data_stock_list" in out
    assert "属主 系统" in out
    assert "种类 数据" in out
    assert "| id | varchar | 否 | 主键 |" in out
    assert "| note | text | 是 | {说明} |" in out
    assert "模型随便写的" not in out
    assert PRODUCT_DISCLAIMER not in out


def _layer(card: str, summary: dict) -> dict:
    return {
        "ok": True,
        "facts": {
            "card": card,
            "key": "dual_ma",
            "display_name": "双均线",
            "start_date": "20200101",
            "end_date": "20201231",
            "summary": summary,
        },
    }


def test_enum_card_fills_counts_and_drops_demo_bars(monkeypatch) -> None:
    monkeypatch.setattr(
        "core.modules.agent.core.infra.present.finalize.run_present",
        lambda **_kwargs: "不该出现",
    )
    out = present_outcome(
        "机会怎么样",
        {
            "reply": "模型随便写的",
            "tools_seen": [
                _layer(
                    "enum",
                    {
                        "total_opportunities": 12,
                        "total_stocks": 300,
                        "avg_per_stock": 1.5,
                        "mean_gap": 8,
                        "dispersion_conclusion": "机会较分散",
                    },
                )
            ],
        },
        provider_id="ntq",
    )
    assert "双均线" in out and "300" in out and "12" in out
    assert "机会较分散" in out
    assert "20200101" in out and "dual_ma" in out
    assert "::bar" not in out
    assert "大部分｜少数｜没有" in out
    assert "模型随便写的" not in out
    assert out.endswith(PRODUCT_DISCLAIMER)


def test_price_bars_use_win_loss_counts() -> None:
    text, kind = fill_display_card(
        [
            _layer(
                "price",
                {
                    "total_investments": 10,
                    "annual_return": 0.12,
                    "win_rate": 60.0,
                    "avg_roi": 0.02,
                    "total_win_investments": 6,
                    "total_loss_investments": 4,
                },
            )
        ]
    )
    assert kind == "price"
    assert "10笔" in text or "10" in text
    assert "12.0%" in text
    assert "60.0%" in text
    assert "::bar 赚的交易 | 60" in text
    assert "::bar 亏的交易 | 40" in text
    assert "偏强｜一般｜偏弱｜这段没赚到" in text
    assert "赚钱的交易占多数" in text


def test_three_layers_become_one_strategy_report() -> None:
    text, kind = fill_display_card(
        [
            _layer("enum", {"total_opportunities": 12, "total_stocks": 300}),
            _layer(
                "price",
                {"total_investments": 10, "annual_return": -0.05, "win_rate": 40},
            ),
            _layer(
                "portfolio",
                {
                    "initial_capital": 1000000,
                    "final_total_equity": 1100000,
                    "total_return": 0.1,
                    "max_drawdown": 0.08,
                    "win_rate": 0.55,
                    "total_trades": 20,
                    "capital_utilization_ratio_pct": 42.5,
                },
            ),
        ]
    )
    assert kind == "strategy"
    assert "## 策略回测报告" in text
    assert "## 机会盘点结果" in text
    assert "## 价格回测结果" in text
    assert "## 资金模拟" in text
    assert "1,000,000" in text and "1,100,000" in text
    assert "10.0%" in text and "8.0%" in text
    assert "55.0%" in text
    assert "42.5%" in text
    assert "-5.0%" in text
    assert "赚了｜大致持平｜亏了" in text
    assert "经常闲着" in text
    assert "还能接受" in text


def test_conclusions_use_existing_cuts() -> None:
    text, _kind = fill_display_card(
        [
            _layer(
                "enum",
                {
                    "total_opportunities": 40,
                    "trigger_ratio": 0.62,
                    "dispersion_conclusion": "均匀",
                },
            ),
            _layer(
                "price",
                {
                    "annual_return": 0.2,
                    "roi_conclusion": "偏正且集中",
                    "win_rate": 48,
                    "avg_duration_in_days": 3,
                    "avg_roi": 0.04,
                },
            ),
            _layer(
                "portfolio",
                {
                    "total_return": 0.05,
                    "max_drawdown": 0.25,
                    "capital_utilization_ratio_pct": 70,
                },
            ),
        ]
    )
    assert "大部分股票都能通过当前策略发现机会" in text
    assert "较为平均地分布在大部分股票中" in text
    assert "较为均匀地分布在时间线上" in text
    assert "整体偏强" in text
    assert "赚钱的交易和亏的差不多" in text
    assert "持仓偏超短" in text
    assert "资金模拟大致持平" in text
    assert "大部分时间都在场里" in text
    assert "比较刺眼" in text


def test_compact_sweeps_follows_sensitivity_rank() -> None:
    from core.modules.agent.core.tools.strategy.read_reports import _compact_sweeps

    out = _compact_sweeps(
        {
            "sensitivity_rank": [
                {"knob": "goal.stop", "impact": "大", "span_label": "12"},
                {"knob": "goal.take", "impact": "小"},
            ],
            "sweeps": [
                {
                    "knob": "goal.take",
                    "knob_label": "止盈",
                    "primary_outcome": "win_rate",
                    "primary_outcome_label": "胜率",
                    "span_label": "3",
                    "levels": [
                        {"value_label": "10%", "metrics": {"win_rate": 50}, "is_baseline": True},
                        {"value_label": "20%", "metrics": {"win_rate": 53}, "is_baseline": False},
                    ],
                    "best": {"value_label": "20%", "metrics": {"win_rate": 53}},
                    "worst": {"value_label": "10%"},
                },
                {
                    "knob": "goal.stop",
                    "knob_label": "止损",
                    "primary_outcome": "total_opportunities",
                    "primary_outcome_label": "机会数",
                    "levels": [
                        {"value_label": "5%", "metrics": {"total_opportunities": 10}, "is_baseline": True},
                        {"value_label": "8%", "metrics": {"total_opportunities": 4}, "is_baseline": False},
                    ],
                    "best": {"value_label": "5%", "metrics": {"total_opportunities": 10}},
                    "worst": {"value_label": "8%"},
                },
            ],
        }
    )
    assert [row["knob"] for row in out] == ["止损", "止盈"]
    assert out[0]["impact"] == "大"
    assert out[0]["rows"][0]["delta"] == "当前配置"
    assert out[0]["trend"] == "大致降低"


def test_attribution_card_uses_sweep_rows(monkeypatch) -> None:
    monkeypatch.setattr(
        "core.modules.agent.core.infra.present.finalize.run_present",
        lambda **_kwargs: "不该出现",
    )
    out = present_outcome(
        "归因怎么样",
        {
            "reply": "模型随便写的",
            "tools_seen": [
                {
                    "tool": "read_report",
                    "ok": True,
                    "kind": "attribution",
                    "facts": {
                        "card": "attribution",
                        "key": "dual_ma",
                        "display_name": "双均线",
                        "layer": "price",
                        "layer_name": "价格回测",
                        "sweeps": [
                            {
                                "knob": "止损",
                                "outcome": "胜率",
                                "best": "8%",
                                "worst": "15%",
                                "best_metric": "62.0%",
                                "span": "12.0%",
                                "impact": "大",
                                "trend": "大致降低",
                                "rows": [
                                    {
                                        "value": "10%",
                                        "metric": "55.0%",
                                        "delta": "当前配置",
                                        "is_baseline": True,
                                    },
                                    {
                                        "value": "8%",
                                        "metric": "62.0%",
                                        "delta": "+7.0%",
                                        "is_baseline": False,
                                    },
                                ],
                            }
                        ],
                    },
                }
            ],
        },
        provider_id="ntq",
    )
    assert "这一层是 价格回测" in out
    assert "#### 止损" in out
    assert "| 10%（当前） | 55.0% | 当前配置 |" in out
    assert "影响大" in out
    assert "大致降低" in out
    assert "#### {参数名}" not in out
    assert "/strategy-design/dual_ma/price" in out
    assert out.endswith(PRODUCT_DISCLAIMER)
    assert "模型随便写的" not in out


def test_rolling_card_keeps_baseline_deltas() -> None:
    text, kind = fill_display_card(
        [
            {
                "ok": True,
                "facts": {
                    "card": "rolling",
                    "key": "dual_ma",
                    "display_name": "双均线",
                    "version": "3",
                    "start": "20200101",
                    "end": "20201231",
                    "window_count": 1,
                    "baseline": {
                        "label": "20200101-20201231",
                        "version_id": "3",
                        "length_days": 366,
                        "dispersion_conclusion": "均匀",
                        "layers": {
                            "enum": {
                                "total_opportunities": {"value": 12, "style": "count"},
                                "trigger_stocks": {"value": 4, "style": "count"},
                                "cv": {"value": 0.3, "style": "number"},
                            },
                            "price": {
                                "win_rate": {"value": 55, "style": "percent"},
                                "avg_roi": {"value": 0.02, "style": "ratio"},
                                "top5_trade_profit_share": {"value": 0.4, "style": "ratio"},
                            },
                            "portfolio": {
                                "max_drawdown": {"value": 0.08, "style": "ratio"},
                                "sharpe_ratio": {"value": 1.2, "style": "number"},
                                "sortino_ratio": {"value": 1.5, "style": "number"},
                                "calmar_ratio": {"value": 0.8, "style": "number"},
                                "total_return": {"value": 0.1, "style": "ratio"},
                            },
                        },
                    },
                    "windows": [
                        {
                            "label": "20190101-20191231",
                            "version_id": "3-roll1",
                            "length_days": 365,
                            "overlap_days": 0,
                            "dispersion_conclusion": "较集中",
                            "layers": {
                                "enum": {
                                    "total_opportunities": {
                                        "value": 9,
                                        "delta": -3,
                                        "style": "count",
                                    },
                                    "trigger_stocks": {"value": 3, "delta": -1, "style": "count"},
                                    "cv": {"value": 0.9, "delta": 0.6, "style": "number"},
                                },
                                "price": {
                                    "win_rate": {"value": 40, "delta": -15, "style": "percent"},
                                    "avg_roi": {"value": 0.01, "delta": -0.01, "style": "ratio"},
                                    "top5_trade_profit_share": {
                                        "value": 0.5,
                                        "delta": 0.1,
                                        "style": "ratio",
                                    },
                                },
                                "portfolio": {
                                    "max_drawdown": {"value": 0.12, "delta": 0.04, "style": "ratio"},
                                    "sharpe_ratio": {"value": 0.4, "delta": -0.8, "style": "number"},
                                    "sortino_ratio": {"value": 0.5, "delta": -1, "style": "number"},
                                    "calmar_ratio": {"value": 0.2, "delta": -0.6, "style": "number"},
                                    "total_return": {"value": 0.03, "style": "ratio"},
                                },
                            },
                        }
                    ],
                },
            }
        ]
    )
    assert kind == "rolling"
    assert "后面 1 段窗口" in text
    assert "| 基准 | 3 | 366 | — |" in text
    assert "| 20190101-20191231 | 3-roll1 | 365 | 0 |" in text
    assert "| 基准 | 12 | 4 | 0.30 |" in text
    assert "9（-3）" in text
    assert "40.0%（-15.0%）" in text
    assert "10.0%" in text
    window_return = [
        line for line in text.splitlines()
        if line.startswith("| 20190101-20191231 |") and "3.0%" in line
    ]
    assert window_return and window_return[0].rstrip().endswith("| 3.0% |")
    assert "大致接近｜有的更高｜有的更低" in text
    assert "20190101-20191231 时间分散：较集中" in text


def test_contract_and_market_cards_fill_known_fields(monkeypatch) -> None:
    monkeypatch.setattr(
        "core.modules.agent.core.infra.present.finalize.run_present",
        lambda **_kwargs: "不该出现",
    )
    contract = present_outcome(
        "这个契约",
        {
            "reply": "模型随便写的",
            "tools_seen": [
                {
                    "ok": True,
                    "facts": {
                        "card": "contract",
                        "key": "stock.kline.daily",
                        "display_name": "股票日K线",
                        "description": "前复权",
                        "type": "time_series",
                        "scope": "per_entity",
                        "custom": False,
                        "list_data_key": "stock.list",
                        "base_time_field": "date",
                        "entity_keys": ["stock_id"],
                        "unique_keys": ["date"],
                    },
                }
            ],
        },
        provider_id="ntq",
    )
    assert "股票日K线" in contract
    assert "来源 系统" in contract
    assert "时序 是" in contract and "按实体 是" in contract
    assert "stock.list" in contract and "stock_id" in contract
    assert PRODUCT_DISCLAIMER not in contract

    market = present_outcome(
        "市场规则",
        {
            "reply": "模型随便写的",
            "tools_seen": [
                {
                    "ok": True,
                    "facts": {
                        "card": "market",
                        "market_id": "china_a_stock",
                        "display_name": "中国A股",
                        "description": "沪深京",
                        "calendar": "SSE",
                        "timezone": "Asia/Shanghai",
                        "currency": "CNY",
                        "trading_days": 242,
                        "allow_short": False,
                        "sell_t": 1,
                        "settle_t": 1,
                        "min_notional": 0,
                        "allow_enter_at_limit_up": False,
                        "allow_exit_at_limit_down": False,
                        "fees": [
                            {
                                "description": "印花税",
                                "side": "sell",
                                "rate": 0.0005,
                                "min_amount": None,
                            }
                        ],
                        "detail": {
                            "location": "CN",
                            "pnl_color_rule": "red_up",
                            "default_ratio": 0.1,
                            "segments": [{"start": "09:30", "end": "11:30"}],
                            "amplitude_rules": [
                                {"name": "科创板", "pattern": "^688", "ratio": 0.2}
                            ],
                            "default_min_lot": 100,
                            "default_lot_step": 100,
                            "lot_rules": [],
                            "strata": [{"name": "科创板", "pattern": "^688"}],
                        },
                    },
                }
            ],
        },
        provider_id="ntq",
    )
    assert "china_a_stock" in market
    assert "红涨" in market and "不允许" in market
    assert "不能买" in market and "不能卖" in market
    assert "| 09:30 | 11:30 |" in market
    assert "| 科创板 | ^688 | 20.0% |" in market
    assert "| 印花税 | 仅卖出 | 0.05% | {最低} |" in market
    assert PRODUCT_DISCLAIMER not in market


def test_named_stock_slice_uses_entity_counts() -> None:
    text, kind = fill_display_card(
        [
            {
                "ok": True,
                "facts": {
                    "card": "slice",
                    "source": "named",
                    "key": "dual_ma",
                    "display_name": "双均线",
                    "rows": [
                        {
                            "code": "600519",
                            "name": "贵州茅台",
                            "enum": {"opportunities": 3},
                            "price": {"trades": 3, "avg_roi": 0.02, "win_rate": 0.67, "hold": 4},
                        }
                    ],
                },
            }
        ]
    )
    assert kind == "slice"
    assert "您点名的 1 只" in text or "您点名的 1只" in text or "点名的 1" in text
    assert "| 600519 | 贵州茅台 | 3 | {完成率} | {间隔天数} |" in text
    assert "2.0%" in text and "67.0%" in text


def test_listed_entities_are_not_called_named() -> None:
    text, kind = fill_display_card(
        [
            {
                "ok": True,
                "facts": {
                    "card": "slice",
                    "source": "list",
                    "layer": "enum",
                    "key": "dual_ma",
                    "display_name": "双均线",
                    "rows": [
                        {
                            "entity_id": "600519",
                            "stock_name": "贵州茅台",
                            "opportunities": 4,
                            "completion_rate": 80,
                            "avg_gap_days": 6,
                        },
                        {
                            "entity_id": "000001",
                            "stock_name": "平安银行",
                            "opportunities": 0,
                            "completion_rate": 0,
                            "avg_gap_days": 0,
                        },
                    ],
                },
            }
        ]
    )
    assert kind == "slice"
    assert "这次列出的" in text
    assert "您点名的" not in text
    assert "| 600519 | 贵州茅台 | 4 | 80.0% | 6 |" in text
    assert "1 只出现过机会，1 只这段没有" in text


def test_latest_fact_wins() -> None:
    text, kind = fill_display_card(
        [
            {
                "ok": True,
                "facts": {
                    "card": "scan",
                    "date": "20261208",
                    "display_name": "双均线",
                    "total_opportunities": 2,
                },
            },
            {
                "ok": True,
                "facts": {
                    "card": "table",
                    "table_name": "cust_data_notes",
                    "owner": "cust",
                    "kind": "map",
                    "primary_key": "id",
                    "fields": [],
                },
            },
        ]
    )
    assert kind == "table"
    assert "cust_data_notes" in text
    assert "对照" in text
    assert "| {字段} |" in text

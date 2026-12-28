# BE performance baseline — slice_based（随机策略；mode 固定）。
# 窗口 / 样本池由 cmd/run.py 用 registry dataset meta 覆盖。
# hooks / core.probability / seed 对齐 userspace random_3pct；勿改测回归时的语义。
settings = {
    "is_enabled": True,
    "meta": {
        "key": "slice_based",
        "display_name": "BE perf slice_based random baseline",
        "description": (
            "Random-entry baseline (same hooks as demo/random_3pct) for "
            "BacktestEngine slice_based total runtime (SliceOrchestrator). "
            "Do not change mode or opportunity semantics when measuring BE regressions."
        ),
        "keywords": ["be_perf", "slice_based", "random"],
    },
    "market_id": "china_a_stock",
    "core": {"probability": 0.03, "seed": 1},
    "data": {
        "base": {
            "data_key": "stock.kline.daily",
            "params": {},
            "indicators": {},
        },
        "required": [],
        "min_required_records": 1,
    },
    "simulation": {
        "retention": {"max_output_versions": 2},
        "execution": {
            "start_date": "20230101",
            "end_date": "20260101",
            "mode": "slice_based",
        },
        "assumption": {
            "template": "custom",
            "tradability": {
                "monitor_price": "close",
                "enter_price": "next_open",
                "exit_price": "close",
                "slippage": {"enter_bps": 0.0, "exit_bps": 0.0},
                "edges": {
                    "no_next_tick": "skip_trade",
                    "allow_enter_at_limit_up": False,
                    "allow_exit_at_limit_down": False,
                },
                "liquidity": {
                    "max_participation_rate": 1.0,
                    "participation_on_exceed": "clip",
                },
                "delisted_exit_price": "last_tradable_close",
            },
        },
        "risk_control": {"skip_enter_when": [], "force_exit_when": []},
    },
    "goal": {
        "expiration": {"fixed_window_in_days": 30, "mode": "open_day"},
        "stop_loss": {"stages": [{"close_invest": True, "ratio": -0.1}]},
        "take_profit": {"stages": [{"close_invest": True, "ratio": 0.2}]},
    },
    "sampling": {
        "use_sampling": True,
        "strategy": "pool",
        "sampling_amount": 10,
        "pool": {"stock_ids": []},
    },
    "enumerator": {"is_verbose": False},
    "output": {"report": {"performance_detail": "full"}},
    "portfolio": {
        "base_version": "latest",
        "initial_capital": 100000,
        "allocation": {
            "mode": "equal_capital",
            "max_portfolio_size": 10,
            "max_weight_per_stock": 1.0,
            "lots_per_trade": 1,
            "kelly_fraction": 0.5,
            "skip_trade_when_insufficient": True,
        },
        "output": {"save_trades": False, "save_equity_curve": False},
    },
    "scanner": {
        "use_strict_previous_trading_day": False,
        "max_cache_days": 10,
        "watch_list": "",
    },
}

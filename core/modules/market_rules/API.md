# Market Rules API 文档

**模块：** `modules.market_rules` · **版本：** `0.6.2`

**最低兼容核心版本：** `0.6.2`

包根仅导出 `MarketRules`。类型从 [`contracts.py`](./contracts.py) 导入。

---

## MarketRules

### mount

`MarketRules.mount(market_id: str) -> MarketRuleset`

- **状态：** `beta`
- **描述：** 挂载当前市场规则（进程级）

### current / market_id / reset

`MarketRules.current() -> MarketRuleset`  
`MarketRules.market_id() -> str`  
`MarketRules.reset() -> None`

- **状态：** `beta`
- **描述：** 取当前规则 / 当前 id / 清除挂载（测试）

### available_ids / default_market_id / for_market / list_catalog_entries

`MarketRules.available_ids() -> list[str]`  
`MarketRules.default_market_id() -> str`  
`MarketRules.resolve_market_id(market_id: str = "") -> str`  
`MarketRules.resolve_calendar_market_id(market_id: str = "") -> str`  
`MarketRules.for_market(market_id: str) -> MarketRuleset`  
`MarketRules.list_catalog_entries() -> list[dict]`  
`MarketRules.set_lot_field_provider(provider) -> None`  
`MarketRules.lot_field_provider() -> callable | None`  
`MarketRules.set_period_provider(provider) -> None`  
`MarketRules.period_provider() -> callable | None`

- **状态：** `beta`
- **描述：** 发现 id；读 `data.json` 默认 id；解析 id/日历键（无 A 股/SSE 偷默认）；不切换 current 的一次性加载；CLI 目录行  
- **lot / period provider（须注入，mount 不装默认）：** strategy 用已 load 的 `stock.list` / `trade.calendar` / `stock.halt_periods` 调用 `set_lot_field_provider` / `set_period_provider`。港股等 `instrument_maps.lot.source=data` 读注入的 `board_lot`；IPO / 停牌由注入快照判定。userspace `demo_periods` 仍可叠加。

---

## MarketRuleset（经 current / mount / for_market）

| 方法 | 说明 |
|------|------|
| `market_id` / `name` / `description` | 身份 |
| `calendar_market_id` / `timezone` / `session` / `currency` / `trading_days_per_year` / `risk_free_key` / `pnl_color_rule` | 元数据；`session` 为日内时段模板 |
| `fee_components` / `known_risk_tags` / `allow_short` / `sell_restriction_t_plus` / `settlement_t_plus` | 费用与交易/交收说明 |
| `min_notional` / `is_notional_sufficient` | 最低名义（澳等） |
| `allow_enter_at_limit_up` / `allow_exit_at_limit_down` | 市场默认贴板门闸 |
| `get_limit_ratio*` / `compute_limit_prices*` / `is_within_price_limit*` / `is_at_limit_*` / `is_one_word_limit_*` | 涨跌停与一字板（OHLC 贴涨/跌停价；ratio 或 `absolute_bands`；``as_of_date`` 同时用于 IPO 窗口和规则生效区间） |
| `resolve_lot_size` / `floor_*` / `is_valid_*` | 手数（`instrument_maps.lot` → 板块 rules → default） |
| `tick_size` / `resolve_tick` / `round_price_to_tick` | 最小报价单位 |
| `is_tradable` / `tradable_gate` / `active_risk_tag_ids` | 停牌等可交易性 |
| `is_allowed_to_sell` | 卖出限制（T+N 交易门闸） |
| `sampling_strata` / `classify_sampling_stratum` | 分层采样键（`sampling.strata`；空=不支持 stratified） |

规则 JSON 里身份匹配用 ``matching.id_pattern``（正则 + ``description``）；时段用 ``match_on: data_period``。详见 [DEC-06](./docs/DECISIONS.md)。

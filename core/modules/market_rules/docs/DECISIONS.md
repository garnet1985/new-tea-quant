# Market Rules 决策

**模块：** `modules.market_rules` · **版本：** `0.1.0`

**最低支持核心版本：** `>=0.5.0`

## DEC-01 取代 market_profile 并改名

- **背景：** `market_profile` 与 TA「Market Profile」撞名；规则应用挂载式配置更合适。
- **决定：** 新模块 `market_rules`；门面 `MarketRules`；实例 `MarketRuleset`；主键 `market_id`。旧模块渐进删除，无兼容再导出。

## DEC-02 挂载式用法

- **决定：** 启动 `mount`；运行期 `current()`；禁止把 ruleset / market_id 当业务传参主路径。测试用 `reset`/`mount` 后门。

## DEC-03 JSON + userspace

- **决定：** core 配置在模块 `markets/{id}.json`；userspace `userspace/system/config/markets/{id}.json` 覆盖或新增。合并用本模块 `merge_market_rules_dicts`。

## DEC-04 首发仅股票三市

- **决定：** 内置 A/港/美；forex/crypto/commodity 不迁入，删旧模块时进 backlog。

## DEC-05 Strategy 只问、不解析规则

- **决定：** 涨跌停/手数/T+/默认费率/年化天数/RF 键/日历键由本模块 JSON + getters 提供；strategy 生产路径 `mount` 后问 `current()`（或 `FeeCalculator.from_mounted_market_rules`）。费率唯一 SSOT 为本模块 `costs.fee_components`；策略 `settings.fees` 已删除（测试可 `FeeCalculator(...)` / `from_rates`）。

## DEC-06 身份匹配统一 id_pattern

- **决定：** 去掉 `start_with` 等分支；板块/标的身份一律 `matching.id_pattern` 正则（完整 `stock_id`，IGNORECASE）。可读性靠同级 `description`；排序靠 `priority` 或 pattern 长度。时段仍 `match_on: data_period`。

## DEC-07 0.x 无双字段兼容读

- **决定：** JSON 字段单 SSOT，不做旧名兜底。例如：`market_id`（不用 `meta.id`）；`trading.min_notional`；bands 仅 `max_price`/`tick` 或 `limit`；risk_tags 仅 `id` + `demo_periods`；时段 dict 仅 `start`/`end`。merge 同时认 `id`/`key` 是异质列表身份（tags vs fees/rules），不是旧字段兼容。

## DEC-08 halt 走独立时段表

- **决定：** `stock.halt_periods` → `sys_data_stock_halt_periods`（区间 PIT）。默认 `period_provider` 直读表；不与 `list_status=P`、ST 表混用。无行=未停牌；userspace `demo_periods` 可叠加演示。爬取填表另轨。

## DEC-09 亚日：session 挂 MR，轴在 BE/strategy

- **决定：** 开收盘/午休等 **session 模板** 属 MarketRules（与 `meta.timezone` 同层）；**哪天开市**仍 CalendarService。Tick 轴生成与双轴（`trade_date` vs `point`）在 BE Timeline / strategy；MR 不拥有回测循环。详见 [USER_GUIDE](./USER_GUIDE.md) session 节；调研底稿已归档于 `docs/backlog/general_market_support/market_rules_research/`。

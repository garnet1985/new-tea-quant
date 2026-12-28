# Market Rules 决策

**模块：** `modules.market_rules` · **版本：** `0.6.2`

**最低兼容核心版本：** `0.6.2`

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

## DEC-08 时段 / 手数字段外注入（不读库）

- **决定：** `stock.halt_periods` → `sys_data_stock_halt_periods`（区间 PIT）。不与 `list_status=P`、ST 表混用。无行=未停牌；userspace `demo_periods` 可叠加演示。爬取填表另轨。
- **边界：** MarketRules 热路径 **不读库**。JSON 声明 `data_key` / `instrument_maps.lot`；`period_provider` 与 `lot_field_provider` 由 strategy 在 contract 一次 load 后注入（`stock.list` / `trade.calendar` / halt contract）。MR 只提供判定与查找。曾用的 mount 默认直读表已废止。
- **注入范围：** 旁路 contract key 由 ``risk_tags`` 的 ``match_on: data_period`` 推导（``MarketRuleset.auto_inject_contract_keys``），不再 JSON 手写清单；虚拟 key（IPO 窗，由 ``stock.list`` list_date + ``trade.calendar`` 开市日推导）不注入 contract。

## DEC-10 规则带生效区间

- **决定：** 涨跌幅条目和费用组件可用 ``effective_from`` / ``effective_until``（含当日，``YYYYMMDD``）。未写日期的条目一直有效；查询不带日期时忽略已截止条目，留下当前规则。
- **回测：** 价格回测问涨跌停时已经传入当天 ``as_of_date``，解析按该日滤规则。投资模拟按成交日取印花税。
- **A 股：** 创业板 2020-08-24 由 ±10%（ST ±5%）改为 ±20%（含 ST）；科创板 2019-07-22 起 ±20%；北交所 2021-11-15 起 ±30%。上市初期无涨跌幅按板块和上市日起点分开：科创 5 日、创业板注册制 5 日、主板注册制（2023-04-10 起上市）5 日、北交所首日。印花税 2023-08-28 由卖出 0.1% 改为 0.05%。
- **其他市场：** 只给有过一次明确切换、且当前文件会把旧值用到全部历史的项目加区间。港股印花税 2021-08-01 由每边 0.1% 改为 0.13%。韩国涨跌幅 2015-06-15 由 ±15% 改为 ±30%（``default_ratio`` 保持现行 30%，此前用一条截止规则）。美股、英国、德国、澳洲没有这类涨跌幅切换；日本涨跌限是示意价位表，不在这里编历史档。

## DEC-09 亚日：session 挂 MR，轴在 BE/strategy

- **决定：** 开收盘/午休等 **session 模板** 属 MarketRules（与 `meta.timezone` 同层）；**哪天开市**仍 CalendarService。Tick 轴生成与双轴（`trade_date` vs `point`）在 BE Timeline / strategy；MR 不拥有回测循环。详见 [ARCHITECTURE.md](./ARCHITECTURE.md)。

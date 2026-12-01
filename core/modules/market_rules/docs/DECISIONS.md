# Market Rules 决策

**模块：** `modules.market_rules` · **版本：** `0.1.0`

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

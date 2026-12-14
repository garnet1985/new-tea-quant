# Market Rules 用户指南

**模块：** `modules.market_rules` · **版本：** `0.6.2`

**最低支持核心版本：** `0.6.1`

## 能干嘛

- 挂载某市场交易规则，供回测询问涨跌停、手数、能否卖出等
- 用 userspace JSON 改默认费率/日历键等，或加自定义市场
- 用 CLI 查看有哪些规则、当前挂了谁

## 内置市场（core `markets/*.json`）

| id | 区域 | 说明 |
|----|------|------|
| `china_a_stock` | 中国 | **系统默认**（`data.json` → `default_market_id`） |
| `hong_kong` | 亚洲 | 港股 |
| `japan_stock` | 亚洲 | 东证；手数 100；绝对价位涨跌限暂未建模 |
| `korea_stock` | 亚洲 | 韩交所；±30%；卖方交易税示意 |
| `us_stock` | 美洲 | 美股 |
| `australia_stock` | 大洋洲 | ASX |
| `uk_stock` | 欧洲 | LSE；买方 SDRT 示意 |
| `germany_stock` | 欧洲 | Xetra |

费率/日历/手数等均可在 userspace 覆盖；也可新增自定义 `{id}.json`。

## 费率（在哪配置、怎么生效）

一句话：**回测的手续费由「市场规则」统一提供，不写在策略 settings 里**——策略 settings 里写了 `fees` 块也会被忽略。这样做是为了保证口径一致：所有策略在同一市场用同一套费率，不会各写各的。

费率的唯一来源：当前挂载市场的 JSON 配置里的 `costs.fee_components`（佣金、印花税等按市场不同）。查看方式：在应用「设置 → 数据范围」选好默认市场后即可看到当前费率。想改费率：编辑 userspace 的 `markets/{id}.json`，改完需要重新 `mount`（或重启进程）才生效。

**Layer-2 已写入规则侧：** `tick` 价位带、`is_tradable`（`risk_tags` + 表/demo 时段）、IPO 窗口关幅度（`as_of_date`）、`min_notional`（澳）、日股 `absolute_bands`。停牌读 `stock.halt_periods` 表。

**身份匹配：** 统一 ``matching.id_pattern``（完整 `stock_id`，IGNORECASE）；``description`` 写人话；可选 ``priority``。时段仍用 ``match_on: data_period``。

**生效区间：** 涨跌幅规则和费用组件可写 ``effective_from`` / ``effective_until``（含当日）。回测按成交日选用；不写日期表示一直有效。已写入的切换：A 股创业板幅度与印花税、港股印花税（2021-08-01 起每边 0.13%）、韩国涨跌幅（2015-06-15 起 ±30%，此前 ±15%）。

约定：前缀 `^688` / `^(300|301)`；后缀 `\\.HK$`。

**Session（亚日）：** `session.segments` 写开收盘；BE `Timeline.from_session_bars(..., bar_interval="1h")` 生成 tick；`1d` 仍等于开市日轴。

**采样分层：** 可选 ``sampling.strata``（`[{id, matching.id_pattern}, …]`）。策略 `sampling.strategy=stratified` 只读当前挂载市场的 strata；A 股已内置科创/创业/北交/主板等；未配置 strata 的市场选 stratified 会校验失败（禁止静默退化）。行业/板块元数据分层不在此（要靠 `stock.list` 字段另议）。

```json
"matching": {
  "description": "科创板 688xxx",
  "id_pattern": "^688"
}
```

## 怎么配

1. 代码：`MarketRules.mount("china_a_stock")`
2. 覆盖：编辑 `userspace/system/config/markets/china_a_stock.json`（只需写要改的字段）
3. 新增：在同目录放新的 `{my_market}.json`（需含可用的 amplitude_limit / lot_size / meta 等）
4. 列表：`python cli.py ls market_rules`

## 常见坑

- 未 `mount` 就 `current()` → RuntimeError
- 改了 userspace JSON 需重新 `mount`（或重启进程）才生效
- 卖出限制是 `trading.sell_restriction_t_plus`，不要和交收天数混用

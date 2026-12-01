# 示例配置：美股（`us_stock`）

> 新规则骨架示意，非现网可加载文件。对照规则调研 + 现 stub（T+0 卖出、无涨跌停、1 股）。

```yaml
meta:
  id: us_stock
  name: 美股
  description: 美国上市普通股（NYSE/Nasdaq 等）；无 A 股式涨跌停与整手
  location: US
  currency: USD
  calendar: NYSE               # 开市日表键（代表美股交易日）
  timezone: America/New_York
  pnl_color_rule: green_up     # UI：绿涨红跌（国际习惯）
  trading_days_per_year: 252
  risk_free_key: macro.sofr    # 示例键；以实际数据契约为准

trading:
  sell_restriction_t_plus: 0   # 当日可卖（允许日交易）
  # settlement_t_plus: 1       # 交收多为 T+1，不驱动卖出门闸
  allow_short: true            # 允许做空（借券细节后置）

boards:
  default:
    description: 美股默认（统一 1 股、无涨跌停）
    rules:
      - type: amplitude
        description: 无每日涨跌停（ratio 0 = 关闭）
        ratio: 0
      - type: lot
        description: 1 股起、1 股步进
        min_lot: 1
        lot_step: 1
      - type: tick
        description: 常见最小变动 0.01 美元（固定 size；与 table_id 二选一）
        size: 0.01
  entries: []

instrument_maps:
  lot:
    description: 默认 1 股；可用 overrides 或数据表覆盖特例
    source: data
    data_key: stock.list
    field: board_lot
    overrides:
      "BRK.A":
        description: 超高价股手数特例（示意）
        min_lot: 1
        lot_step: 1
  tick:
    description: 默认 0.01；低价股等可用 inline overrides
    source: inline
    overrides:
      "SOME.PENNY":
        description: 极低价股 tick 示例
        size: 0.0001

costs:
  fee_components:
    - key: commission
      description: 券商佣金；零售常近 0，回测可配
      side: both
      charge: dynamic
      rate: 0
      min_amount: 0
      is_tax: false

# 熔断 / 停牌：用 risk_tags 表达「命中则不可交易或限制」，不是 A 股式 amplitude
# 日线回测若无 halt 数据，可先空列表；有数据再打开 matching
risk_tags:
  - id: trading_halt
    description: 个股停牌/暂停交易（含部分 LULD 暂停日）
    matching:
      match_on: data_period    # 示意：依赖 halt 时段数据
      data_key: stock.halt_periods   # 契约键示例，需 pack 提供
    rules:
      - type: tradable
        description: 停牌日不可开平仓
        allow_enter: false
        allow_exit: false
  # 全市场熔断（market-wide circuit breaker）更偏「当日 session 状态」，
  # 日线常简化为日历/数据标记；完整模型属后置，见文末说明
```

## 与 A 股对照

| 项 | A 股 | 美股 |
|----|------|------|
| `sell_restriction_t_plus` | 1 | 0 |
| `allow_short` | false | true |
| `amplitude` | 10%/20%/30% + ST 5% | 关闭（0） |
| `lot` | 板块 rules | default 1 + 可选 map |
| `boards.entries` | 科创/创业/北交 | 空 |
| `risk_tags` | st / star_st | halt（示意） |
| 印花税 | 卖方 dynamic | 无 |
| `instrument_maps` | `rules_only` | `data`/`inline` 示例 |

## 熔断：我们缺什么？

当前五大类里**没有单独的「熔断」大类**，和 A 股涨跌停也不一样：

| 机制 | 更像什么 | 本骨架怎么挂 |
|------|----------|--------------|
| A 股涨跌停 | 价格幅度限制 | `boards` / `risk_tags` 的 `type: amplitude` |
| 美股个股 halt / LULD 暂停 | 时段内不可交易 | `risk_tags` + `type: tradable`（上表示意）+ 数据时段 |
| 全市场熔断（跌幅触发暂停） | 市场当日状态 | 日线常靠数据/日历标记；完整盘中熔断属第 3 层引擎后置 |

因此：**不是漏了「涨跌停」字段，而是「可交易性暂停」要用 risk_tag + 数据，且 `type: tradable` 是新 rule 类型，实现时需补进统一 Rule 表。** 上例已示范；无 halt 数据时可 `risk_tags: []`。

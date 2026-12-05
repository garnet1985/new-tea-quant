# 示例配置：港股（`hong_kong`）

> 新规则骨架示意，非现网可加载文件。对照 [../hong_kong.md](../hong_kong.md)：无涨跌停、每股 board lot、价位表、双边印花税。

```yaml
meta:
  id: hong_kong
  name: 港股
  description: 联交所现货；无 A 式涨跌停；手数与 tick 按标的/价位表
  location: HK
  currency: HKD
  calendar: HKEX
  timezone: Asia/Hong_Kong
  pnl_color_rule: green_up
  trading_days_per_year: 247
  risk_free_key: macro.hibor

trading:
  sell_restriction_t_plus: 0   # 允许日交易
  # settlement_t_plus: 2       # 交收常 T+2；不驱动卖出门闸
  allow_short: true

boards:
  default:
    description: 港股默认（无涨跌停；lot/tick 多走 map / 价位表）
    rules:
      - type: amplitude
        description: 无每日涨跌停
        ratio: 0
      - type: lot
        description: fallback；真实手数以 instrument_maps 为准
        min_lot: 100
        lot_step: 100
      - type: tick
        description: HKEX Spread Table（按价格带）
        table_id: hk_spread    # 与 size 二选一；表由 MP/pack 注册
  entries: []

instrument_maps:
  lot:
    description: 每股 board lot 不同；从列表/旁表读
    source: data
    data_key: stock.list
    field: board_lot
    # overrides:               # 仅稀疏例外才写
    #   "0700.HK":
    #     min_lot: 100
    #     lot_step: 100

costs:
  fee_components:
    - key: commission
      description: 券商佣金，买卖双边
      side: both
      charge: dynamic
      rate: 0.00025             # 示意；回测可配
      min_amount: 0
      is_tax: false
    - key: stamp_duty
      description: 印花税，买卖双方；约成交额 0.1%（向上取整等细则可后置）
      side: both
      charge: dynamic
      rate: 0.001
      # round: ceil_hkd        # 可选取整规则
      is_tax: true
    - key: trading_fee
      description: 交易所交易费等（示意合并）
      side: both
      charge: dynamic
      rate: 0.0000565
      is_tax: false

risk_tags:
  - id: trading_halt
    description: 停牌日不可交易
    matching:
      match_on: data_period
      data_key: stock.halt_periods
    rules:
      - type: tradable
        description: 停牌不可开平
        allow_enter: false
        allow_exit: false
```

## 与 A / 美对照（要点）

| 项 | A 股 | 港股 | 美股 |
|----|------|------|------|
| `sell_restriction_t_plus` | 1 | 0 | 0 |
| `amplitude` | 分档 | 关（0） | 关（0） |
| `lot` | 板块 rules | **`instrument_maps` data** | default 1 |
| `tick` | `size: 0.01` | **`table_id: hk_spread`** | `size: 0.01` |
| 印花税 | 仅卖 | **双边** | 无 |
| `risk_tags` | ST + IPO + halt | halt | halt |
